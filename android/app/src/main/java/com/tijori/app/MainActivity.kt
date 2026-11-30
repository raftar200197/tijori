package com.tijori.app

import android.Manifest
import android.annotation.SuppressLint
import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.pm.ApplicationInfo
import android.content.pm.PackageManager
import android.graphics.Color
import android.net.Uri
import android.os.Bundle
import android.provider.OpenableColumns
import android.util.Base64
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.webkit.JavascriptInterface
import android.webkit.PermissionRequest
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.SystemBarStyle
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import android.widget.FrameLayout
import android.widget.Toast
import org.json.JSONObject
import kotlin.concurrent.thread

/** Full-screen WebView around the Tijori web app. */
class MainActivity : ComponentActivity() {

    private lateinit var webView: WebView

    /** File input waiting for the system picker. */
    private var fileCallback: ValueCallback<Array<Uri>>? = null

    /** Mic request from the page waiting for the Android permission dialog. */
    private var pendingMicRequest: PermissionRequest? = null

    /** Shared item (JSON) waiting for the page to take it. Read from the JS thread. */
    @Volatile
    private var pendingShare: String? = null

    private val pickFile =
        registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
            fileCallback?.onReceiveValue(
                WebChromeClient.FileChooserParams.parseResult(result.resultCode, result.data),
            )
            fileCallback = null
        }

    private val askMic =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
            pendingMicRequest?.let { if (granted) it.grant(it.resources) else it.deny() }
            pendingMicRequest = null
        }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        val neutral = ContextCompat.getColor(this, R.color.neutral)
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.light(neutral, Color.BLACK),
            navigationBarStyle = SystemBarStyle.light(neutral, Color.BLACK),
        )
        super.onCreate(savedInstanceState)

        // chrome://inspect works on debug builds only.
        WebView.setWebContentsDebuggingEnabled(
            applicationInfo.flags and ApplicationInfo.FLAG_DEBUGGABLE != 0,
        )

        webView = WebView(this).apply {
            setBackgroundColor(neutral)
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            // Spoken answers start after the network round trip, not on the tap itself.
            settings.mediaPlaybackRequiresUserGesture = false
            webViewClient = AppWebViewClient()
            webChromeClient = AppChromeClient()
            // Only Tijori pages ever load here (see AppWebViewClient), so only they see this.
            addJavascriptInterface(ShareBridge(), "TijoriNative")
        }
        // WebView ignores its own padding when drawing the page, so pad a container instead.
        val root = FrameLayout(this).apply {
            setBackgroundColor(neutral)
            addView(webView, FrameLayout.LayoutParams(MATCH_PARENT, MATCH_PARENT))
        }
        setContentView(root)

        // Keep content clear of the status bar, navigation bar and keyboard.
        ViewCompat.setOnApplyWindowInsetsListener(root) { view, insets ->
            val bars = insets.getInsets(
                WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.ime(),
            )
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            WindowInsetsCompat.CONSUMED
        }

        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (webView.canGoBack()) webView.goBack() else finish()
            }
        })

        if (savedInstanceState == null) {
            webView.loadUrl(APP_URL)
            handleShare(intent)
        } else {
            webView.restoreState(savedInstanceState)
        }
    }

    /** A share arrived while Tijori was already open (launchMode singleTask). */
    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        handleShare(intent)
    }

    /**
     * Reads a shared file or text and queues it for the page. The page uploads it
     * through the normal flow, so all API calls stay in the web app.
     */
    private fun handleShare(intent: Intent?) {
        if (intent?.action != Intent.ACTION_SEND) return
        val uri = streamUri(intent)
        val text = intent.getStringExtra(Intent.EXTRA_TEXT)

        thread {
            val json = when {
                uri != null -> readFile(uri)
                !text.isNullOrBlank() -> JSONObject().put("kind", "text").put("text", text).toString()
                else -> null
            } ?: return@thread
            pendingShare = json
            runOnUiThread {
                // If the page is already up it takes it now; otherwise it takes it on load.
                webView.evaluateJavascript("window.dispatchEvent(new Event('tijori:share'))", null)
            }
        }
    }

    @Suppress("DEPRECATION")
    private fun streamUri(intent: Intent): Uri? =
        if (android.os.Build.VERSION.SDK_INT >= 33) {
            intent.getParcelableExtra(Intent.EXTRA_STREAM, Uri::class.java)
        } else {
            intent.getParcelableExtra(Intent.EXTRA_STREAM)
        }

    /** Returns the file as JSON with base64 bytes, or null (with a message) if it can't be used. */
    private fun readFile(uri: Uri): String? {
        var name = "shared-file"
        var size = -1L
        contentResolver.query(uri, null, null, null, null)?.use { c ->
            if (c.moveToFirst()) {
                c.getColumnIndex(OpenableColumns.DISPLAY_NAME).takeIf { it >= 0 }?.let { name = c.getString(it) }
                c.getColumnIndex(OpenableColumns.SIZE).takeIf { it >= 0 && !c.isNull(it) }?.let { size = c.getLong(it) }
            }
        }
        if (size > MAX_SHARE_BYTES) {
            toast("File is over 5 MB. Please compress and try again.")
            return null
        }
        val bytes = try {
            contentResolver.openInputStream(uri)?.use { it.readBytes() }
        } catch (_: Exception) {
            null
        }
        if (bytes == null) {
            toast("Couldn't read that file.")
            return null
        }
        if (bytes.size > MAX_SHARE_BYTES) {
            toast("File is over 5 MB. Please compress and try again.")
            return null
        }
        val type = contentResolver.getType(uri) ?: "application/octet-stream"
        return JSONObject()
            .put("kind", "file")
            .put("name", name)
            .put("type", type)
            .put("base64", Base64.encodeToString(bytes, Base64.NO_WRAP))
            .toString()
    }

    private fun toast(message: String) = runOnUiThread {
        Toast.makeText(this, message, Toast.LENGTH_LONG).show()
    }

    /** Exposed to the page as window.TijoriNative. */
    private inner class ShareBridge {
        /** Returns the queued shared item once, then clears it. */
        @JavascriptInterface
        fun takeSharedItem(): String? = synchronized(this@MainActivity) {
            pendingShare.also { pendingShare = null }
        }
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        webView.saveState(outState)
    }

    override fun onDestroy() {
        webView.destroy()
        super.onDestroy()
    }

    private inner class AppWebViewClient : WebViewClient() {
        /** Stay in the app for Tijori pages; open everything else in the browser. */
        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
            val url = request.url
            if (url.host == Uri.parse(APP_URL).host) return false
            try {
                startActivity(Intent(Intent.ACTION_VIEW, url))
            } catch (_: ActivityNotFoundException) {
                // Nothing can open it; ignore.
            }
            return true
        }
    }

    private inner class AppChromeClient : WebChromeClient() {
        /** The page asked for the mic: grant it once Android allows RECORD_AUDIO. */
        override fun onPermissionRequest(request: PermissionRequest) {
            if (PermissionRequest.RESOURCE_AUDIO_CAPTURE !in request.resources) {
                request.deny()
                return
            }
            val hasMic = ContextCompat.checkSelfPermission(
                this@MainActivity, Manifest.permission.RECORD_AUDIO,
            ) == PackageManager.PERMISSION_GRANTED
            if (hasMic) {
                request.grant(arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE))
            } else {
                pendingMicRequest?.deny()
                pendingMicRequest = request
                askMic.launch(Manifest.permission.RECORD_AUDIO)
            }
        }

        /** <input type="file"> opens the system picker (images and PDFs). */
        override fun onShowFileChooser(
            webView: WebView,
            callback: ValueCallback<Array<Uri>>,
            params: FileChooserParams,
        ): Boolean {
            fileCallback?.onReceiveValue(null)
            fileCallback = callback
            return try {
                pickFile.launch(params.createIntent())
                true
            } catch (_: ActivityNotFoundException) {
                fileCallback = null
                false
            }
        }
    }

    companion object {
        const val APP_URL = "https://tijori-frontend.vercel.app/"

        /** Same 5 MB limit as the web app and backend. */
        const val MAX_SHARE_BYTES = 5L * 1024 * 1024
    }
}
