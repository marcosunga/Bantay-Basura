"""
Thin wrapper around the Supabase Python client.

If SUPABASE_URL / keys are not configured (e.g. running the demo locally
without a Supabase project yet), the app falls back to an in-memory SQLite-like
store so the dashboard, predictions, and chatbot still work end-to-end.
This makes the project runnable in ~2 minutes for evaluation, while staying
production-ready once real Supabase credentials are supplied.
"""
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import Config

_client = None
_using_supabase = False


def get_client():
    """Return a live Supabase client, or None if not configured."""
    global _client, _using_supabase
    if _client is not None:
        return _client

    if Config.SUPABASE_URL and (Config.SUPABASE_SERVICE_KEY or Config.SUPABASE_ANON_KEY):
        try:
            from supabase import create_client

            key = Config.SUPABASE_SERVICE_KEY or Config.SUPABASE_ANON_KEY

            # Give every Supabase request a hard timeout. Without this, a
            # wrong SUPABASE_URL (e.g. a placeholder copied straight from
            # .env.example) or an unreachable project makes every request
            # hang for a long time before failing -- which is exactly what
            # made the dashboard feel like it "loads forever and shows no
            # data." Repository-layer try/except then catches the resulting
            # timeout and falls back to the demo dataset within a few
            # seconds instead of tens of seconds.
            try:
                from supabase.lib.client_options import ClientOptions
                options = ClientOptions(postgrest_client_timeout=8, storage_client_timeout=8)
                _client = create_client(Config.SUPABASE_URL, key, options=options)
            except TypeError:
                # Older/newer supabase-py versions may not accept `options`
                # in the same shape -- fall back to the plain constructor
                # rather than failing the whole app over a timeout tweak.
                _client = create_client(Config.SUPABASE_URL, key)

            _using_supabase = True
            return _client
        except Exception as exc:  # pragma: no cover
            print(f"[supabase_client] Falling back to local store: {exc}")

    return None


def is_live() -> bool:
    return _using_supabase
