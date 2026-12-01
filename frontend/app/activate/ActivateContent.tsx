"use client";

import { useEffect, useRef } from "react";
import { useSearchParams } from "next/navigation";

import { useActivationMutation } from "@/redux/services/authApiSlice";
import useSpotifyRouter from "@/hooks/authhooks/useSpotifyRouter";
import { useToast } from "@/components/ToastProvider/ToastProvider";

export default function ActivateContent() {
  const searchParams = useSearchParams();

  const uid = searchParams.get("uid");
  const token = searchParams.get("token");

  const [activation, { isLoading }] = useActivationMutation();

  const { replace } = useSpotifyRouter();
  const { success, error } = useToast();

  const hasActivated = useRef(false);

  useEffect(() => {
    if (!uid || !token) {
      return;
    }

    if (hasActivated.current) {
      return;
    }

    hasActivated.current = true;

    const activateAccount = async () => {
      try {
        await activation({
          uid,
          token,
        }).unwrap();

        success("Your account has been activated successfully!");

        replace("/auth/login");
      } catch (err) {
        console.error("Activation error:", err);

        error(
          "Activation failed. The link may be invalid or expired."
        );
      }
    };

    activateAccount();
  }, [uid, token, activation, replace, success, error]);

  if (!uid || !token) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-black text-white">
        <div className="text-center">
          <h1 className="text-xl font-semibold">
            Check your email
          </h1>

          <p className="mt-2 text-gray-400">
            Please use the activation link sent to your email.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-black text-white">
      <div className="text-center">
        {isLoading ? (
          <>
            <h1 className="text-xl font-semibold">
              Activating your account...
            </h1>

            <p className="mt-2 text-gray-400">
              Please wait.
            </p>
          </>
        ) : (
          <p className="text-gray-400">
            Processing activation...
          </p>
        )}
      </div>
    </div>
  );
}
