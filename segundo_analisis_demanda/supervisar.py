"""Corrida prolongada con presupuesto de una noche y recuperación de suspensión."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from codigo import configuracion as cfg, evaluacion_riesgos as er, evaluacion_riesgos_kpis as ek
from analisis_riesgos.supervisar_corrida import detener

CARPETA = cfg.CARPETA_RIESGOS_KPIS


def invalidas(carpeta, despertar=None):
    casos = []
    for replica, politica in ek.trabajos():
        path = ek.ruta(carpeta, replica, politica)
        if politica == "caso_base" or not path.exists():
            continue
        t = pd.read_csv(path)
        if t.empty:
            continue
        mala = ~(t.calendario_optimo & t.cantidades_optimas)
        if mala.any():
            i = int(mala.to_numpy().nonzero()[0][0])
            f = t.iloc[i]
            diferencia = float(f.calendario_tiempo_s)-float(f.tiempo_s)
            reloj = diferencia > 60
            if not f.cantidades_optimas and despertar is not None:
                reloj |= time.time()-despertar < 300 and path.stat().st_mtime >= despertar-60
            casos.append({"replica": replica, "politica": politica, "indice": i,
                          "interrupcion_reloj": bool(reloj), "diferencia_relojes_s": diferencia})
    return casos


def reparar(carpeta, casos):
    import shutil
    copia = Path(tempfile.mkdtemp(prefix="capstone_paso2_suspension_"))
    for c in casos:
        path = ek.ruta(carpeta, c["replica"], c["politica"])
        shutil.copy2(path, copia / f"r{c['replica']}_{c['politica']}.csv")
        er._csv_atomico(path, pd.read_csv(path).iloc[:c["indice"]])
    return str(copia)


def progreso():
    partes = []
    for r, p in ek.trabajos():
        path = ek.ruta(CARPETA, r, p)
        n = len(pd.read_csv(path)) if path.exists() else 0
        partes.append(f"r{r}/{p} {n}/52")
    return "; ".join(partes)


def registrar(evento, **datos):
    momento = datetime.now(ZoneInfo("America/Santiago")).isoformat(timespec="seconds")
    with (CARPETA / "supervision.jsonl").open("a") as f:
        f.write(json.dumps({"momento": momento, "evento": evento, **datos}, ensure_ascii=False)+"\n")


def main():
    import signal
    def interrumpir(_s, _f):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, interrumpir)
    CARPETA.mkdir(parents=True, exist_ok=True)
    registrar("supervisor_iniciado", sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), presupuesto_horas=15)
    limite = time.time()+15*3600
    despertar = None
    for intento in range(1, 31):
        casos = invalidas(CARPETA, despertar)
        if casos:
            if not all(c["interrupcion_reloj"] for c in casos):
                registrar("requiere_revision", casos=casos)
                return 3
            registrar("recuperacion", casos=casos, respaldo=reparar(CARPETA, casos))
        restantes = (limite-time.time())/3600
        if restantes <= 0:
            registrar("presupuesto_agotado")
            return 5
        log = Path("/tmp/capstone_paso2_corrida.log")
        with log.open("a") as f:
            proceso = subprocess.Popen(["caffeinate", "-i", sys.executable, "-u", "-m",
                "codigo.evaluacion_riesgos_kpis", "--horas", str(restantes)],
                cwd=ek.RAIZ, env={**os.environ, "LC_ALL": "C"}, stdout=f, stderr=subprocess.STDOUT,
                start_new_session=True)
        registrar("corrida_iniciada", intento=intento, pid=proceso.pid)
        activo, reloj = time.monotonic(), time.time()
        recuperar = False
        try:
            while proceso.poll() is None:
                time.sleep(30)
                a, r = time.monotonic(), time.time()
                salto = (r-reloj)-(a-activo)
                activo, reloj = a, r
                if salto > 60:
                    despertar = r
                    registrar("suspension_observada", duracion_aproximada_s=salto)
                print(progreso(), flush=True)
                casos = invalidas(CARPETA, despertar)
                if casos:
                    detener(proceso)
                    casos = invalidas(CARPETA, despertar)
                    if not all(c["interrupcion_reloj"] for c in casos):
                        registrar("requiere_revision", casos=casos)
                        return 3
                    registrar("recuperacion", casos=casos, respaldo=reparar(CARPETA, casos))
                    recuperar = True
                    break
        except BaseException:
            detener(proceso)
            raise
        if recuperar:
            continue
        codigo = proceso.wait()
        if codigo:
            registrar("fallo", codigo=codigo)
            return codigo
        estado = json.loads((CARPETA/"estado.json").read_text())
        if not estado["completo"]:
            registrar("presupuesto_agotado", estado=estado)
            return 5
        registrar("finalizado")
        print("Corrida completa, lista para auditoría.", flush=True)
        return 0
    return 4


if __name__ == "__main__":
    sys.exit(main())
