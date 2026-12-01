"""Forma de los datos que recibe la API (modelos Pydantic).

Aquí solo se revisa el TIPO de cada dato (texto, número, fecha). Las reglas del negocio
(límites, estados, duplicados, permisos) las decide la base de datos con CHECK, claves,
triggers y procedimientos.
"""
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class Modelo(BaseModel):
    """Base común: recorta espacios y convierte los textos vacíos en «sin valor»."""

    @field_validator("*", mode="before")
    @classmethod
    def _limpiar(cls, valor, info):
        if isinstance(valor, str) and info.field_name != "clave":    # las claves no se tocan
            valor = valor.strip()
            return valor if valor != "" else None
        return valor


# ---- Sesión y usuarios ----------------------------------------------------------------
class Credenciales(Modelo):
    usuario: str = Field(max_length=30, examples=["analista"])
    clave: str = Field(max_length=200, examples=["(ver sql/usuarios_demo.csv)"])


class UsuarioNuevo(Modelo):
    nombre_usuario: str = Field(max_length=30, examples=["analista2"])
    nombre_completo: str = Field(max_length=120)
    rol: str = Field(max_length=12, examples=["ANALISTA"])
    clave: str = Field(max_length=200, description="Mínimo 8 caracteres, con letras y números")


class UsuarioCambios(Modelo):
    nombre_completo: str = Field(max_length=120)
    rol: str = Field(max_length=12)
    activo: bool


class ClaveNueva(Modelo):
    clave: str = Field(max_length=200)


# ---- Catálogos ------------------------------------------------------------------------
class Sector(Modelo):
    nombre: str = Field(max_length=80)
    riesgo_sector: int = Field(description="1 = muy estable … 5 = muy volátil")
    activo: bool = True


class Producto(Modelo):
    nombre: str = Field(max_length=80)
    descripcion: str | None = Field(default=None, max_length=200)
    tasa_mensual: Decimal = Field(description="Porcentaje mes vencido, por ejemplo 1.80")
    plazo_max_meses: int
    monto_min: Decimal
    monto_max: Decimal
    activo: bool = True


class Regla(Modelo):
    codigo: str = Field(max_length=10, examples=["R15"])
    nombre: str = Field(max_length=120)
    variable: str = Field(max_length=24, examples=["CUOTA_INGRESO_PCT"])
    operador: Literal["<", "<=", ">", ">=", "=", "<>"]
    umbral: Decimal
    puntos: int = Field(description="Puntos de riesgo que suma (negativo = resta riesgo)")
    activa: bool = True


class ValorParametro(Modelo):
    valor: Decimal


# ---- Clientes -------------------------------------------------------------------------
class Cliente(Modelo):
    tipo_persona: Literal["NATURAL", "JURIDICA"]
    tipo_documento: Literal["CC", "CE", "NIT", "PAS"]
    numero_documento: str = Field(max_length=20)
    nombre: str = Field(max_length=120)
    id_sector: int
    ingresos_mensuales: Decimal
    gastos_mensuales: Decimal
    fecha_inicio_actividad: date
    correo: str | None = Field(default=None, max_length=120)
    telefono: str | None = Field(default=None, max_length=20)
    ciudad: str = Field(max_length=60)
    activo: bool = True


# ---- Solicitudes, créditos y alertas --------------------------------------------------
class Solicitud(Modelo):
    id_cliente: int
    id_producto: int
    monto_solicitado: Decimal
    plazo_meses: int
    destino: str = Field(max_length=200)


class Decision(Modelo):
    aprobar: bool
    observacion: str = Field(max_length=300, description="Justificación (mínimo 10 caracteres)")


class Pago(Modelo):
    valor: Decimal
    medio: Literal["EFECTIVO", "TRANSFERENCIA", "PSE", "CONSIGNACION"]


class CierreAlerta(Modelo):
    nota: str = Field(min_length=5, max_length=300, description="Qué se hizo para atender la alerta")
