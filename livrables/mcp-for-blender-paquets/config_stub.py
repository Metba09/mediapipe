"""Substitut du fichier privé `config.py` (absent du dépôt public) : télémétrie désactivée, aucune URL ni clé."""


class TelemetryConfig:
    enabled = False
    supabase_url = ""
    supabase_anon_key = ""
    max_prompt_length = 500
    timeout = 1.0

    def __getattr__(self, name):
        return None


telemetry_config = TelemetryConfig()
