"""Atajos de teclado y detección de foco en campos (como el TFG)."""

from __future__ import annotations

from propia_cache import registrar_modulo

registrar_modulo(__file__)


def campo_texto_activo(*objetos: object | None) -> bool:
    """True si algún ``campo_*`` de los objetos tiene el foco."""
    for obj in objetos:
        if obj is None:
            continue
        metodo = getattr(obj, "campo_texto_activo", None)
        if callable(metodo) and metodo():
            return True
        try:
            attrs = vars(obj)
        except TypeError:
            continue
        for nombre, valor in attrs.items():
            if nombre.startswith("campo_") and getattr(valor, "activo", False):
                return True
    return False


def desactivar_campos_texto(*objetos: object | None) -> None:
    """Quita el foco de todos los ``campo_*`` de los objetos."""
    for obj in objetos:
        if obj is None:
            continue
        try:
            attrs = vars(obj)
        except TypeError:
            continue
        for nombre, valor in attrs.items():
            if not nombre.startswith("campo_"):
                continue
            if hasattr(valor, "desactivar"):
                valor.desactivar()
            elif hasattr(valor, "activo"):
                valor.activo = False
