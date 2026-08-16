"""
Serviço de validação auxiliar para demonstrar Service Graph no Jaeger.
Este serviço simula uma validação externa que a API principal chama.
"""
from __future__ import annotations

import os
from opentelemetry import trace
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from src.observability import configure_observability

# Configurar observabilidade
os.environ.setdefault("OTEL_SERVICE_NAME", "validation-service")
configure_observability()

# Obter tracer
tracer = trace.get_tracer(__name__)

app = FastAPI(
    title="Serviço de Validação",
    description="Valida registros extraídos contra regras de negócio",
    version="1.0.0",
)


class ValidacaoRequest(BaseModel):
    """Dados para validação"""
    cpf_cliente: str
    valor_contrato: float
    numero_contrato: str


class ValidacaoResponse(BaseModel):
    """Resultado da validação"""
    valido: bool
    erros: list[str]


@app.get("/health")
def health() -> dict[str, str]:
    """Health check"""
    return {"status": "ok", "service": "validation"}


@app.post("/validar-registros")
async def validar_registros(
    dados: ValidacaoRequest,
    x_trace_id: str | None = Header(None),
    x_correlation_id: str | None = Header(None),
) -> ValidacaoResponse:
    """
    Valida registros contra regras de negócio.

    Esta função é chamada pela API principal e aparecerá como um serviço
    separado na "System Architecture" do Jaeger.
    """
    with tracer.start_as_current_span("validacao_registros") as span:
        span.set_attribute("correlation_id", x_correlation_id or "")
        span.set_attribute("trace_id", x_trace_id or "")

        erros = []

        # Validação 1: CPF não pode ser vazio
        if not dados.cpf_cliente or not dados.cpf_cliente.strip():
            erros.append("CPF do cliente não pode estar vazio")

        # Validação 2: Valor contrato deve ser positivo
        if dados.valor_contrato <= 0:
            erros.append("Valor do contrato deve ser maior que zero")

        # Validação 3: Número contrato não pode ser vazio
        if not dados.numero_contrato or not dados.numero_contrato.strip():
            erros.append("Número do contrato não pode estar vazio")

        # Validação 4: Simular regra de negócio - valor máximo
        if dados.valor_contrato > 1_000_000:
            erros.append("Valor do contrato excede limite máximo de R$ 1.000.000")

        span.set_attribute("erros_count", len(erros))
        return ValidacaoResponse(
            valido=len(erros) == 0,
            erros=erros,
        )


@app.post("/validar-cpf")
async def validar_cpf(
    cpf: str,
    x_trace_id: str | None = Header(None),
    x_correlation_id: str | None = Header(None),
) -> dict:
    """
    Valida um CPF usando um serviço externo simulado.
    """
    with tracer.start_as_current_span("validacao_cpf") as span:
        span.set_attribute("correlation_id", x_correlation_id or "")
        span.set_attribute("trace_id", x_trace_id or "")

        # Validação simples de CPF (verifica comprimento e se tem apenas dígitos)
        cpf_limpo = cpf.replace(".", "").replace("-", "")

        if len(cpf_limpo) != 11:
            span.set_attribute("resultado", "invalido_digitos")
            return {"valido": False, "motivo": "CPF deve ter 11 dígitos"}

        if not cpf_limpo.isdigit():
            span.set_attribute("resultado", "invalido_caracteres")
            return {"valido": False, "motivo": "CPF deve conter apenas dígitos"}

        # Verificar se todos os dígitos são iguais (CPF inválido)
        if len(set(cpf_limpo)) == 1:
            span.set_attribute("resultado", "invalido_repetido")
            return {"valido": False, "motivo": "CPF com dígitos repetidos é inválido"}

        span.set_attribute("resultado", "valido")
        return {"valido": True, "cpf_normalizado": cpf_limpo}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
