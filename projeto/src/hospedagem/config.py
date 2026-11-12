"""Configuração central via Dynaconf.

Ordem de precedência (a última vence):
  settings.toml  ->  .secrets.toml  ->  variáveis de ambiente HOSPEDAGEM_*
Ex.: HOSPEDAGEM_HOSTEX__ACCESS_TOKEN="..."  (dois underscores = aninhamento)
"""

from pathlib import Path

from dynaconf import Dynaconf, Validator

PROJECT_ROOT = Path(__file__).resolve().parents[2]

settings = Dynaconf(
    root_path=PROJECT_ROOT,
    settings_files=["settings.toml", ".secrets.toml"],
    envvar_prefix="HOSPEDAGEM",
    environments=True,
    env_switcher="HOSPEDAGEM_ENV",
    env="development",
    validators=[
        Validator("hostex.base_url", must_exist=True, is_type_of=str),
        Validator("hostex.timeout", must_exist=True, is_type_of=(int, float), gt=0),
    ],
)
