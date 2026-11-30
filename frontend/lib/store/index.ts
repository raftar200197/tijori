import { configureStore } from "@reduxjs/toolkit";
import { useDispatch, useSelector } from "react-redux";
import items from "./slices/items";
import retrieve from "./slices/retrieve";
import settings from "./slices/settings";
import ui from "./slices/ui";

export const makeStore = () =>
  configureStore({
    reducer: { ui, settings, items, retrieve },
  });

export type AppStore = ReturnType<typeof makeStore>;
export type RootState = ReturnType<AppStore["getState"]>;
export type AppDispatch = AppStore["dispatch"];

export const useAppDispatch = useDispatch.withTypes<AppDispatch>();
export const useAppSelector = useSelector.withTypes<RootState>();
