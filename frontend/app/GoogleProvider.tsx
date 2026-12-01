"use client";

import { ReactNode } from "react";
import { GoogleOAuthProvider } from "@react-oauth/google";

interface GoogleProviderProps {
  children: ReactNode;
}

export default function GoogleProvider({
  children,
}: GoogleProviderProps) {
  const clientId ="757134103235-ucvnipcvmhq82jabj9d2cbh736e498dn.apps.googleusercontent.com"

  if (!clientId) {
    console.error(
      "NEXT_PUBLIC_GOOGLE_CLIENT_ID is not defined"
    );

    return <>{children}</>;
  }

  return (
    <GoogleOAuthProvider clientId={clientId}
    
    >
      {children}
    </GoogleOAuthProvider>
  );
}
