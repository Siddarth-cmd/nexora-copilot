import { useEffect, useMemo, useState, type ReactNode } from "react";
import type { Session } from "@supabase/supabase-js";
import { supabase } from "../lib/supabaseClient";
import { AuthContext, type AuthContextValue } from "./AuthContext";

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;

    // INITIAL_SESSION and subsequent changes share one ordered event stream.
    let timer: number | undefined;
    let generation = 0;
    const { data: sub } = supabase.auth.onAuthStateChange((_event, next) => {
      if (!active) return;
      window.clearTimeout(timer);
      const remaining = (next?.expires_at ?? 0) * 1000 - Date.now();
      const current = ++generation;
      if (next && remaining > 0 && _event === "INITIAL_SESSION") {
        // Revalidate a restored browser session before rendering its workspace.
        void supabase.auth.getUser(next.access_token).then(({ data }) => {
          if (!active || generation !== current) return;
          setSession(data.user?.id === next.user.id && Date.now() < (next.expires_at ?? 0) * 1000 ? next : null);
          setLoading(false);
        }).catch(() => {
          if (!active || generation !== current) return;
          setSession(null);
          setLoading(false);
        });
        timer = window.setTimeout(() => setSession(null), remaining);
        return;
      }
      setSession(remaining > 0 ? next : null);
      if (remaining > 0) timer = window.setTimeout(() => setSession(null), remaining);
      setLoading(false);
    });

    return () => {
      window.clearTimeout(timer);
      active = false;
      sub.subscription.unsubscribe();
    };
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      session,
      user: session?.user ?? null,
      loading,
      async signUp(email, password) {
        const { data, error } = await supabase.auth.signUp({
          email,
          password,
          options: { emailRedirectTo: window.location.origin + '/onboarding/profile' },
        });
        if (error) return { error: error.message };
        // With email confirmation enabled, Supabase returns no session until the link is clicked.
        return { error: null, needsEmailConfirmation: !data.session };
      },
      async signIn(email, password) {
        const { error } = await supabase.auth.signInWithPassword({ email, password });
        return { error: error ? error.message : null };
      },
      async signOut() {
        const { error } = await supabase.auth.signOut();
        return { error: error ? error.message : null };
      },
    }),
    [session, loading],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
