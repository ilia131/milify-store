"use client";
import { useState,type ReactNode } from "react";
import { Provider } from "react-redux";
import { configureStore } from "@reduxjs/toolkit";
import { apiSlice } from "@/redux/services/apiSlice";

export default function Providers({children}:{children:ReactNode}){
 const [store]=useState(()=>configureStore({reducer:{[apiSlice.reducerPath]:apiSlice.reducer},middleware:g=>g().concat(apiSlice.middleware)}));
 return <Provider store={store}>{children}</Provider>;
}
