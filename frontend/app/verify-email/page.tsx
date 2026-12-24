"use client";
import Link from "next/link";
import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { PublicNav } from "@/components/Shell";
import { api } from "@/lib/api";
import { errText } from "@/components/ui";

function Check() {
  const token = useSearchParams().get("token") || ""; const [s, setS] = useState("Verifying…");
  useEffect(() => { if (!token) { setS("This link is missing its token."); return; } api.verifyEmail(token).then(() => setS("Email verified.")).catch((e) => setS(errText(e))); }, [token]);
  return <p role="status" className="mt-6 text-sm">{s} <Link className="underline" href="/login">Sign in</Link></p>;
}
export default function Verify() { return <><PublicNav /><main className="mx-auto max-w-sm px-4 py-12"><h1 className="text-2xl font-semibold">Email verification</h1><Suspense><Check /></Suspense></main></>; }
