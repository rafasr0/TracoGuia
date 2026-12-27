"""Tradução de textos do plugin, sem depender do idioma do Krita nem de Qt."""
from .translations import ENGLISH

LANGUAGES = (("en", "English"), ("pt_BR", "Português (Brasil)"))
DEFAULT = "en"
_language = DEFAULT


def current():
    return _language


def set_language(code):
    """Até uma configuração antiga ou inválida deve permitir abrir o painel."""
    global _language
    _language = code if any(code == key for key, _ in LANGUAGES) else DEFAULT


def tr(source):
    """Traduzir somente textos da interface, antes de inserir nomes do usuário."""
    return ENGLISH.get(source, source) if _language == "en" else source


def variants(source):
    """Nomes gravados em arquivos podem vir de qualquer idioma do painel."""
    return (source, ENGLISH.get(source, source))
