"""Auditoría de entradas, inventarios, conservación, λ y pares del paso 2."""

import argparse
import json

import numpy as np
import pandas as pd

from codigo import configuracion as cfg, evaluacion_riesgos as er, evaluacion_riesgos_kpis as ek
from codigo import horizonte_rodante


def iguales(a, b, mensaje):
    if not np.allclose(np.asarray(a, dtype=float), np.asarray(b, dtype=float), rtol=0, atol=1e-7):
        raise AssertionError(mensaje)


def auditar_clasificacion(carpeta):
    """Reconstruye cortes y resúmenes desde las trayectorias, sin usar el resumidor."""
    ids = ["replica", "semana"]
    tablas = {p: pd.concat([pd.read_csv(ek.ruta(carpeta, r, p)) for r in range(2)],
                           ignore_index=True).set_index(ids).sort_index()
              for p in ("caso_base", "metodologia")}
    metodo = tablas["metodologia"]
    etiquetas = pd.read_csv(carpeta/"clasificacion.csv").set_index(ids).sort_index()
    if len(etiquetas) != 104 or not etiquetas.index.is_unique or not etiquetas.index.equals(metodo.index):
        raise AssertionError("Identidad de las 104 clases incorrecta.")
    iguales(etiquetas.servicio_clasificador, metodo.fill_rate_red, "El clasificador no usa el servicio de la metodología.")
    q20, q80 = np.quantile(metodo.fill_rate_red.to_numpy(), [.2, .8], method="linear")
    if q20 < q80:
        esperadas = np.where(metodo.fill_rate_red <= q20, "desfavorable",
                             np.where(metodo.fill_rate_red >= q80, "favorable", "neutro"))
    else:
        esperadas = np.where(metodo.fill_rate_red < q20, "desfavorable",
                             np.where(metodo.fill_rate_red > q80, "favorable", "neutro"))
    if not np.array_equal(etiquetas.clase.to_numpy(), esperadas):
        raise AssertionError("Clases incompatibles con P20/P80.")
    cortes = json.loads((carpeta/"cortes.json").read_text())
    iguales([cortes["p20"], cortes["p80"]], [q20, q80], "Cortes guardados incorrectos")
    pares = pd.read_csv(carpeta/"pareadas_semanas.csv").set_index(ids).sort_index()
    if not pares.index.equals(metodo.index) or not pares.clase.equals(etiquetas.clase):
        raise AssertionError("Los pares no conservan las mismas etiquetas.")
    for c in ("costo_operacional", "fill_rate_red", "unidades_faltantes", "oferta_no_admitida", "km"):
        iguales(pares[c+"_base"], tablas["caso_base"][c], "Valor del caso base en los pares")
        iguales(pares[c+"_metodo"], metodo[c], "Valor de la metodología en los pares")
        iguales(pares[c+"_diferencia"], metodo[c]-tablas["caso_base"][c], "Diferencia pareada")
    resumen = pd.read_csv(carpeta/"resumen_clases.csv").set_index(["politica", "clase"])
    if not resumen.index.is_unique:
        raise AssertionError("Grupos duplicados.")
    detalle = pd.read_csv(carpeta/"hospitales_clases.csv")
    for politica, tabla in tablas.items():
        tabla = tabla.join(etiquetas[["clase"]])
        for clase, g in [("total", tabla), *tabla.groupby("clase")]:
            f = resumen.loc[(politica, clase)]
            iguales(f.semanas, len(g), "Número de semanas del grupo")
            iguales(f.costo_operacional, g.costo_operacional.mean(), "Costo del grupo")
            iguales(f.fill_rate_red, g.fill_rate_red.mean(), "Servicio medio del grupo")
            iguales(f.fill_rate_acumulado, 1-g.unidades_faltantes.sum()/g.demanda_total.sum(), "Servicio acumulado del grupo")
            hs = detalle[(detalle.politica == politica) & (detalle.clase == clase)]
            nombres = json.loads((carpeta/"manifiesto.json").read_text())["hospitales"]
            if len(hs) != len(nombres) or not hs.hospital.is_unique:
                raise AssertionError("Hospitales duplicados o ausentes en un grupo.")
            for i, nombre in enumerate(nombres):
                hf = hs.set_index("hospital").loc[nombre]
                d, z = g[f"demanda_h{i:02d}"], g[f"faltante_h{i:02d}"]
                iguales(hf.fill_rate, 1-z.sum()/d.sum(), "Servicio hospitalario del grupo")
                iguales(hf.semanas_sin_atencion, ((d > 0) & (z == d)).sum(), "Semanas sin atención")
    print("Clasificación P20/P80, etiquetas compartidas y resúmenes de red/hospitales: consistentes.")


def auditar(carpeta=cfg.CARPETA_RIESGOS_KPIS, parcial=False):
    m = json.loads((carpeta/"manifiesto.json").read_text())
    for nombre, esperado in m["archivos_sha256"].items():
        if er._sha(ek.RAIZ/nombre) != esperado:
            raise AssertionError(f"Cambió el archivo {nombre}")
    if er._sha(carpeta/"realizaciones.csv") != m["realizaciones_sha256"]:
        raise AssertionError("Cambió la realidad congelada.")
    if m["lambda"] != 2_000_000 or m["n_escenarios_internos"] != 30:
        raise AssertionError("El protocolo exige λ = 2.000.000 y 30 escenarios internos.")
    ins = horizonte_rodante.preparar_insumos()
    realidad = pd.read_csv(carpeta/"realizaciones.csv")
    faltantes, filas = [], 0
    for replica, politica in ek.trabajos():
        path = ek.ruta(carpeta, replica, politica)
        if not path.exists():
            faltantes.append(f"r{replica}/{politica} ausente")
            continue
        t = pd.read_csv(path)
        if list(t.semana) != list(range(len(t))) or len(t) > 52:
            raise AssertionError("Secuencia de semanas inválida.")
        if len(t) != 52:
            faltantes.append(f"r{replica}/{politica}: {len(t)}/52")
        if t.empty:
            continue
        if not (t.replica == replica).all() or not (t.politica == politica).all():
            raise AssertionError("Identidad de trayectoria incompatible.")
        lam = 2_000_000 if politica == "metodologia" else 0
        if not (t.lambda_equidad == lam).all():
            raise AssertionError("λ incompatible con la política.")
        if politica != "caso_base" and not (t.calendario_optimo & t.cantidades_optimas).all():
            raise AssertionError("Resoluciones fuera de tolerancia.")
        if politica != "caso_base" and (not np.isfinite(t.calendario_gap).all()
                or (t.calendario_gap < 0).any() or (t.calendario_gap > cfg.GAP_MIP+1e-8).any()):
            raise AssertionError("Gap del calendario incompatible con la tolerancia.")
        for f in t.itertuples():
            x = realidad[(realidad.replica == replica) & (realidad.semana == f.semana)].sort_values("dia")
            if len(x) != 7 or list(x.dia) != list(range(7)) or not (x.fecha_lunes == f.fecha_lunes).all():
                raise AssertionError("Fechas o días de la realización incompatibles.")
            iguales(f.oferta_total, x.oferta.sum(), "Oferta incorrecta")
            iguales(f.demanda_total, x[m["hospitales"]].to_numpy().sum(), "Demanda de red incorrecta")
            iguales(f.unidades_faltantes,
                    sum(getattr(f, f"faltante_h{i:02d}") for i in range(len(m["hospitales"]))),
                    "Faltantes de red y hospitales incompatibles")
            for i, nombre in enumerate(m["hospitales"]):
                d, z = getattr(f, f"demanda_h{i:02d}"), getattr(f, f"faltante_h{i:02d}")
                iguales(d, x[nombre].sum(), "Demanda hospitalaria incorrecta")
                if not np.isfinite(z) or not 0 <= z <= d:
                    raise AssertionError("Faltantes hospitalarios inválidos.")
            b, h = np.array(json.loads(f.estado_final_banco)), np.array(json.loads(f.estado_final_hospitales))
            if (b.shape != (5,) or h.shape != (len(ins.hospitales), 5) or not np.isfinite(b).all()
                    or not np.isfinite(h).all() or (b < 0).any() or (h < 0).any()):
                raise AssertionError("Estado por edad inválido.")
            if not np.equal(b, np.floor(b)).all() or not np.equal(h, np.floor(h)).all():
                raise AssertionError("El inventario debe conservar unidades enteras.")
            if b[0] != 0 or (h[:, 0] != 0).any() or b.sum() > ins.capacidad_banco or (h.sum(axis=1) > ins.hospitales.capacidad_maxima.to_numpy()).any():
                raise AssertionError("Edades o capacidades inválidas.")
            iguales(b.sum(), f.inventario_final_banco, "Banco por edad")
            iguales(h.sum(), f.inventario_final_hospitales, "Hospitales por edad")
        inicial = horizonte_rodante.estado_inicial_semana(ins)
        iguales(t.inventario_inicial_banco.iloc[0], inicial.inventario_banco.sum(), "Inicio banco")
        iguales(t.inventario_inicial_hospitales.iloc[0], inicial.inventario_hospitales.sum(), "Inicio hospitales")
        iguales(t.inventario_inicial_banco.iloc[1:], t.inventario_final_banco.iloc[:-1], "Continuidad banco")
        iguales(t.inventario_inicial_hospitales.iloc[1:], t.inventario_final_hospitales.iloc[:-1], "Continuidad hospitales")
        admitida = t.oferta_total-t.oferta_no_admitida
        if (admitida < 0).any() or (admitida > t.oferta_total).any():
            raise AssertionError("Oferta admitida inválida.")
        iguales(t.inventario_inicial_banco+t.inventario_inicial_hospitales+admitida,
                t.demanda_total-t.unidades_faltantes+t.unidades_vencidas+t.inventario_final_banco+t.inventario_final_hospitales,
                "Conservación de producto")
        iguales(t.costo_operacional, t.costo_total-t.penalizacion_terminal, "Costo operacional")
        componentes = t[["costo_transporte", "costo_holding_banco", "costo_holding_hospitales", "costo_shortage", "costo_wastage"]]
        if not np.isfinite(componentes.to_numpy()).all():
            raise AssertionError("Costos no finitos.")
        iguales(t.costo_operacional, componentes.sum(axis=1), "Componentes del costo")
        iguales(t.costo_transporte, ins.parametros["costo_km"]*t.km, "Transporte")
        iguales(t.costo_shortage, ins.parametros["costo_shortage"]*t.unidades_faltantes, "Costo de faltantes")
        iguales(t.fill_rate_red, 1-t.unidades_faltantes/t.demanda_total, "Servicio red")
        filas += len(t)
    if faltantes and not parcial:
        raise AssertionError("Evaluación parcial: "+"; ".join(faltantes))
    if not faltantes:
        auditar_clasificacion(carpeta)
    print(f"{filas}/260 semanas de políticas auditadas: entradas, λ, inventarios, producto y costos consistentes.")
    print("PARCIAL: "+"; ".join(faltantes) if faltantes else "COMPLETO: 104 semanas con λ, 104 del caso base y 52 de control.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--permitir-parcial", action="store_true")
    auditar(parcial=p.parse_args().permitir_parcial)
