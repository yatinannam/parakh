"""The mock HMS as a FastAPI app. State lives in memory and is rebuilt on every reset."""

from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import AwareDatetime, BaseModel

from parakh.hms.seed import HmsSeed
from parakh.hms.store import HmsError, HmsStore


class _ResetBody(BaseModel):
    seed: HmsSeed
    clock: AwareDatetime


class _BookBody(BaseModel):
    doctor_id: str
    date: str
    time: str
    patient_phone: str


def create_app(seed: HmsSeed, clock: datetime) -> FastAPI:
    store = HmsStore(seed, clock)
    app = FastAPI(title="Parakh mock HMS")

    @app.exception_handler(HmsError)
    async def _hms_error(_: Request, exc: HmsError) -> JSONResponse:
        return JSONResponse({"detail": exc.detail}, status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def _invalid(_: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first["loc"] if p != "body")
        return JSONResponse({"detail": f"invalid {where}: {first['msg']}"}, status_code=422)

    @app.post("/reset")
    def reset(body: _ResetBody) -> dict[str, bool]:
        store.reset(body.seed, body.clock)
        return {"ok": True}

    @app.get("/clock")
    def get_clock() -> dict[str, str]:
        return {"clock": store.clock().isoformat()}

    @app.get("/doctors")
    def doctors() -> list[dict[str, str]]:
        return store.doctors()

    @app.get("/slots")
    def slots(doctor_id: str, date: str) -> dict[str, list[str]]:
        return {"slots": store.slots(doctor_id, date)}

    @app.post("/appointments", status_code=201)
    def book(body: _BookBody) -> dict[str, str]:
        return store.book(body.doctor_id, body.date, body.time, body.patient_phone)

    @app.delete("/appointments/{appointment_id}", status_code=204)
    def cancel(appointment_id: str) -> Response:
        store.cancel(appointment_id)
        return Response(status_code=204)

    @app.get("/state")
    def state() -> dict[str, object]:
        return store.state()

    return app
