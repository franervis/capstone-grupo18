"""Tablas y figuras de lectura; no altera entradas ni estados de la simulación."""

import os
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from codigo import configuracion as cfg
from codigo import evaluacion_riesgos as er
from codigo import evaluacion_riesgos_kpis as ek


def generar_resumen(carpeta):
    carpeta = Path(carpeta)
    avances = []
    for replica, politica in ek.trabajos():
        path = ek.ruta(carpeta, replica, politica)
        t = pd.read_csv(path) if path.exists() else pd.DataFrame()
        avances.append({"replica": replica, "politica": politica, "semanas": len(t),
                        "en_tolerancia": bool(politica == "caso_base" or t.empty or
                                              (t.calendario_optimo & t.cantidades_optimas).all())})
    completo = all(a["semanas"] == cfg.SEMANAS_RIESGOS_KPIS and a["en_tolerancia"] for a in avances)
    er._json_atomico(carpeta / "estado.json", {"completo": completo, "avances": avances})
    if not completo:
        (carpeta / "informe.md").write_text("# Segundo análisis de riesgos\n\nEstado: **PARCIAL**. "
            "Las clases se calculan únicamente con las 104 semanas completas.\n\n"
            + "\n".join(f"- Réplica {a['replica']}, {a['politica']}: {a['semanas']}/52 semanas; "
                         f"tolerancia: {a['en_tolerancia']}" for a in avances) + "\n")
        print("Estado parcial; sin clasificación definitiva.")
        return
    generar_final(carpeta)


def generar_final(carpeta):
    from codigo.horizonte_rodante import preparar_insumos
    ins = preparar_insumos()
    todo = ek.cargar_corridas(carpeta)
    metodo = todo[todo.politica == "metodologia"].copy()
    clases, cortes = ek.clasificar(metodo)
    etiquetas = clases[["replica", "semana", "fill_rate_red", "clase"]].rename(
        columns={"fill_rate_red": "servicio_clasificador"})
    er._csv_atomico(carpeta / "clasificacion.csv", etiquetas)
    er._json_atomico(carpeta / "cortes.json", cortes)
    principal = etiquetar_pares(todo, etiquetas)
    resumenes, detalle = [], []
    for politica in ("caso_base", "metodologia"):
        t = principal[principal.politica == politica]
        for clase, g in [("total", t), *t.groupby("clase", sort=True)]:
            r, h = resumir_grupo(g, ins)
            resumenes.append({"politica": politica, "clase": clase, **r})
            detalle.append(h.assign(politica=politica, clase=clase))
    resumen = pd.DataFrame(resumenes)
    h = pd.concat(detalle, ignore_index=True)
    er._csv_atomico(carpeta / "resumen_clases.csv", resumen)
    er._csv_atomico(carpeta / "hospitales_clases.csv", h)
    pares = comparar(principal[principal.politica == "caso_base"], metodo)
    pares = pares.merge(etiquetas[["replica", "semana", "clase"]], on=["replica", "semana"], validate="one_to_one")
    er._csv_atomico(carpeta / "pareadas_semanas.csv", pares)
    comparacion = []
    for clase, g in [("total", pares), *pares.groupby("clase", sort=True)]:
        comparacion.append({"clase": clase, **resumir_pares(g)})
    er._csv_atomico(carpeta / "comparacion_clases.csv", pd.DataFrame(comparacion))
    mensual = []
    for (p, mes), g in todo.assign(mes=pd.to_datetime(todo.fecha_lunes).dt.month).groupby(["politica", "mes"]):
        r, _ = resumir_grupo(g, ins)
        mensual.append({"politica": p, "mes": int(mes), **r})
    er._csv_atomico(carpeta / "resumen_mensual.csv", pd.DataFrame(mensual))
    controles, hospitales_control, componentes_control = [], [], []
    for replica in cfg.REPLICAS_CONTROL_RIESGOS_KPIS:
        a = todo[(todo.replica == replica) & (todo.politica == "control_lambda0")]
        b = metodo[metodo.replica == replica]
        pair = comparar(a, b)
        er._csv_atomico(carpeta / f"control_lambda_pares_r{replica}.csv", pair)
        for periodo, ids in [("todo_el_anio", pair), ("oferta_no_menor_demanda", pair[pair.oferta_total >= pair.demanda_total])]:
            if len(ids):
                r0, h0 = resumir_grupo(a[a.semana.isin(ids.semana)], ins)
                r2, h2 = resumir_grupo(b[b.semana.isin(ids.semana)], ins)
                hc = h0.merge(h2, on="hospital", suffixes=("_lambda0", "_lambda_elegido"), validate="one_to_one")
                hc["diferencia_servicio_pp"] = 100*(hc.fill_rate_lambda_elegido-hc.fill_rate_lambda0)
                hospitales_control.append(hc.assign(replica=replica, periodo=periodo))
                for componente in ("costo_transporte", "costo_holding_banco", "costo_holding_hospitales", "costo_shortage", "costo_wastage"):
                    componentes_control.append({"replica": replica, "periodo": periodo, "componente": componente,
                        "lambda0": r0[componente], "lambda_elegido": r2[componente],
                        "diferencia": r2[componente]-r0[componente]})
                controles.append({"replica": replica, "periodo": periodo, **resumir_pares(ids),
                                  "fill_rate_peor_lambda0": r0["fill_rate_peor_hospital"],
                                  "fill_rate_peor_lambda_elegido": r2["fill_rate_peor_hospital"],
                                  "fill_rate_sjm_lambda0": r0["fill_rate_sjm"],
                                  "fill_rate_sjm_lambda_elegido": r2["fill_rate_sjm"]})
    er._csv_atomico(carpeta / "control_lambda_resumen.csv", pd.DataFrame(controles))
    er._csv_atomico(carpeta / "control_lambda_hospitales.csv", pd.concat(hospitales_control, ignore_index=True))
    er._csv_atomico(carpeta / "control_lambda_componentes.csv", pd.DataFrame(componentes_control))
    alterna, _ = ek.clasificar(metodo.assign(fill_rate_red=-metodo.costo_operacional))
    alterna = alterna[["replica", "semana", "clase"]].rename(columns={"clase": "clase_costo"}).merge(
        etiquetas, on=["replica", "semana"], validate="one_to_one")
    er._csv_atomico(carpeta / "clasificacion_alternativa_costo.csv", alterna)
    por_mes = principal[principal.politica == "metodologia"].assign(
        mes=lambda x: pd.to_datetime(x.fecha_lunes).dt.month).groupby(["mes", "clase"]).size().rename("semanas").reset_index()
    er._csv_atomico(carpeta / "clases_por_mes.csv", por_mes)
    esfuerzo = todo.groupby("politica").agg(semanas=("tiempo_s", "size"),
        tiempo_medio_s=("tiempo_s", "mean"), tiempo_p95_s=("tiempo_s", lambda s: s.quantile(.95)),
        tiempo_maximo_s=("tiempo_s", "max"), suma_tiempos_s=("tiempo_s", "sum")).reset_index()
    er._csv_atomico(carpeta / "esfuerzo_computacional.csv", esfuerzo)
    dibujar(carpeta, principal, ins)
    escribir(carpeta, resumen, h, pd.DataFrame(comparacion), pd.DataFrame(controles), cortes, alterna)
    er._json_atomico(carpeta / "procedencia_resumen.json", {
        "script_sha256": er._sha(Path(__file__)),
        "clasificador_sha256": er._sha(Path(ek.__file__)),
        "trayectorias_sha256": {str(ek.ruta(carpeta, r, p).relative_to(carpeta)): er._sha(ek.ruta(carpeta, r, p))
                                 for r, p in ek.trabajos()},
    })
    print(f"Análisis completo: {carpeta / 'informe.md'}")


def etiquetar_pares(todo, etiquetas):
    """Una sola etiqueta por realización, compartida por ambas políticas."""
    ids = ["replica", "semana"]
    if etiquetas.duplicated(ids).any():
        raise ValueError("Etiquetas duplicadas.")
    t = todo[todo.politica.isin(("caso_base", "metodologia"))]
    salida = t.merge(etiquetas[ids+["clase"]], on=ids, how="left", validate="many_to_one")
    if salida.clase.isna().any() or len(salida) != 2*len(etiquetas):
        raise ValueError("Faltan pares o etiquetas compartidas.")
    return salida


def comparar(base, metodo):
    ids = ["replica", "semana"]
    b, m = (t.sort_values(ids).reset_index(drop=True) for t in (base, metodo))
    comunes = ids+["fecha_lunes", "oferta_total", "demanda_total"]+[c for c in b if c.startswith("demanda_h")]
    if len(b) != len(m) or b.duplicated(ids).any() or not b[comunes].equals(m[comunes]):
        raise ValueError("La comparación requiere exactamente las mismas realizaciones.")
    salida = b[ids+["fecha_lunes", "oferta_total", "demanda_total"]].copy()
    for c in ("costo_operacional", "fill_rate_red", "unidades_faltantes", "oferta_no_admitida", "km"):
        salida[c+"_base"] = b[c]
        salida[c+"_metodo"] = m[c]
        salida[c+"_diferencia"] = m[c]-b[c]
    return salida


def resumir_pares(g):
    costo_b, costo_m = g.costo_operacional_base.mean(), g.costo_operacional_metodo.mean()
    d, fr = g.costo_operacional_diferencia, g.fill_rate_red_diferencia
    return {"semanas": len(g), "costo_comparador": costo_b, "costo_metodologia": costo_m,
            "diferencia_costo": float(d.mean()), "cambio_costo_relativo": costo_m/costo_b-1,
            "diferencia_servicio_pp": 100*float(fr.mean()),
            "semanas_menor_costo": int((d < -1e-7).sum()),
            "semanas_mayor_servicio": int((fr > 1e-9).sum()),
            "semanas_menor_servicio": int((fr < -1e-9).sum()),
            "diferencia_costo_p05": float(d.quantile(.05)), "diferencia_costo_p95": float(d.quantile(.95))}


def hospitales(g, ins):
    filas = []
    for i, nombre in enumerate(ins.hospitales.nombre):
        d, z = g[f"demanda_h{i:02d}"], g[f"faltante_h{i:02d}"]
        fr = 1-z/d.replace(0, np.nan)
        fila = {"hospital": nombre, "demanda": int(d.sum()), "faltante": int(z.sum()),
                "fill_rate": float(1-z.sum()/d.sum()) if d.sum() else np.nan,
                "peor_semana": float(fr.min()), "semanas_con_demanda": int((d > 0).sum()),
                "semanas_sin_atencion": int(((d > 0) & (d == z)).sum())}
        for u in cfg.UMBRALES_SERVICIO_RIESGOS:
            bajo = fr < u
            rachas = []
            for _, indices in g.groupby("replica").groups.items():
                # Los huecos de una clase y el cambio de réplica cortan las rachas.
                serie = pd.Series(bajo.loc[indices].to_numpy(), index=g.loc[indices, "semana"])
                rachas.append(er.racha_maxima(serie.reindex(range(cfg.SEMANAS_RIESGOS_KPIS), fill_value=False)))
            fila[f"semanas_bajo_{round(100*u)}"] = int(bajo.sum())
            fila[f"racha_bajo_{round(100*u)}"] = max(rachas, default=0)
        filas.append(fila)
    return pd.DataFrame(filas)


def resumir_grupo(g, ins):
    h = hospitales(g, ins)
    peor = h.sort_values("fill_rate").iloc[0]
    r = {"semanas": len(g),
         **{c: float(g[c].mean()) for c in er.KPIS_RESUMEN if c in g},
         "fill_rate_acumulado": 1-g.unidades_faltantes.sum()/g.demanda_total.sum(),
         "costo_p95": float(g.costo_operacional.quantile(.95)),
         "costo_peor_10pct": er.costo_cola(g.costo_operacional),
         "servicio_p05": float(g.fill_rate_red.quantile(.05)),
         "fill_rate_peor_hospital": float(peor.fill_rate), "peor_hospital": peor.hospital,
         "fill_rate_tres_peores": float(h.fill_rate.nsmallest(3).mean()),
         "brecha_hospitales": float(h.fill_rate.max()-h.fill_rate.min()),
         "oferta_no_admitida_acumulada": g.oferta_no_admitida.sum()/g.oferta_total.sum()}
    sjm = h[h.hospital.str.contains("Maipo")]
    if len(sjm):
        r.update(fill_rate_sjm=float(sjm.fill_rate.iloc[0]), semanas_sin_atencion_sjm=int(sjm.semanas_sin_atencion.iloc[0]))
    return r, h


def dibujar(carpeta, principal, ins):
    os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir())/"capstone_mpl_paso2"))
    os.environ.setdefault("XDG_CACHE_HOME", str(Path(tempfile.gettempdir())/"capstone_cache_paso2"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colores = {"caso_base": "#748294", "metodologia": "#007f86"}
    nombres = {"caso_base": "Caso base", "metodologia": "Metodología + λ"}
    fig, axs = plt.subplots(2, 2, figsize=(12, 7), sharex=True)
    fechas = pd.to_datetime(["2024-01-01", "2024-04-01", "2024-07-01", "2024-10-01"])
    for replica in range(cfg.REPLICAS_RIESGOS_KPIS):
        for politica, color in colores.items():
            t = principal[(principal.replica == replica) & (principal.politica == politica)].sort_values("semana")
            x = pd.to_datetime(t.fecha_lunes)
            estilo = "--" if politica == "caso_base" else "-"
            axs[replica, 0].plot(x, t.costo_operacional/1e6, color=color, ls=estilo, label=nombres[politica])
            axs[replica, 1].plot(x, 100*t.fill_rate_red, color=color, ls=estilo, label=nombres[politica])
        axs[replica, 0].set_ylabel(f"Trayectoria {replica+1}\nCosto semanal (millones de UM)")
        axs[replica, 1].set_ylabel("Demanda atendida (%)")
        minimo = 5*np.floor(100*principal.fill_rate_red.min()/5)-5
        axs[replica, 1].set_ylim(max(0, minimo), 101)
        for ax in axs[replica]:
            ax.set_xticks(fechas, ["Ene", "Abr", "Jul", "Oct"])
            ax.grid(alpha=.2)
    axs[0, 0].legend(frameon=False)
    axs[0, 1].legend(frameon=False)
    fig.suptitle("Dos trayectorias nuevas · λ = 2.000.000 · sin perturbaciones ±10%")
    fig.tight_layout()
    fig.savefig(carpeta / "evolucion_costo_servicio.png", dpi=180)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 5))
    cc = {"desfavorable": "#b44738", "neutro": "#8a97a5", "favorable": "#007f86"}
    for clase, t in principal[principal.politica == "metodologia"].groupby("clase"):
        ax.scatter(100*t.fill_rate_red, t.costo_operacional/1e6, label=f"{clase.capitalize()} (n={len(t)})", c=cc[clase], alpha=.8, s=28)
    ax.set_xlabel("Demanda semanal atendida por la metodología (%)")
    ax.set_ylabel("Costo operacional semanal (millones de UM)")
    ax.set_title("Clasificación por servicio observado · 104 semanas")
    ax.legend(frameon=False)
    ax.grid(alpha=.2)
    fig.tight_layout()
    fig.savefig(carpeta / "clasificacion_servicio_costo.png", dpi=180)
    plt.close(fig)
    sjm = next(i for i, n in enumerate(ins.hospitales.nombre) if "Maipo" in n)
    fig, axs = plt.subplots(2, 1, figsize=(11, 6), sharex=True, sharey=True)
    for replica, ax in enumerate(axs):
        for politica, color in colores.items():
            t = principal[(principal.replica == replica) & (principal.politica == politica)].sort_values("semana")
            servicio = 1-t[f"faltante_h{sjm:02d}"]/t[f"demanda_h{sjm:02d}"].replace(0, np.nan)
            ax.plot(pd.to_datetime(t.fecha_lunes), 100*servicio, color=color,
                    ls="--" if politica == "caso_base" else "-", label=nombres[politica])
        control = ek.ruta(carpeta, replica, "control_lambda0")
        if control.exists():
            t = pd.read_csv(control).sort_values("semana")
            servicio = 1-t[f"faltante_h{sjm:02d}"]/t[f"demanda_h{sjm:02d}"].replace(0, np.nan)
            ax.plot(pd.to_datetime(t.fecha_lunes), 100*servicio, color="#bb722c", ls=":",
                    label="Metodología sin λ (control)")
        ax.set_ylabel(f"Trayectoria {replica+1}\nDemanda atendida (%)")
        ax.set_ylim(-2, 102)
        ax.set_xticks(fechas, ["Ene", "Abr", "Jul", "Oct"])
        ax.grid(alpha=.2)
    axs[0].legend(frameon=False, fontsize=9)
    fig.suptitle("San José de Maipo · servicio y control de equidad")
    fig.tight_layout()
    fig.savefig(carpeta / "san_jose_de_maipo.png", dpi=180)
    plt.close(fig)


def escribir(carpeta, r, h, pares, controles, cortes, alterna):
    def num(x):
        return f"{x:,.0f}".replace(",", ".")
    def pct(x):
        return f"{100*x:.2f}%".replace(".", ",")
    def dec(x, signo=False):
        return (f"{x:+.2f}" if signo else f"{x:.2f}").replace(".", ",")
    nombres_politica = {"caso_base": "Caso base", "metodologia": "Metodología con λ", "control_lambda0": "Control sin λ"}
    nombres_meses = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
    mensual = pd.read_csv(carpeta / "resumen_mensual.csv")
    mensual = mensual[mensual.politica == "metodologia"]
    meses_debiles = "; ".join(f"{nombres_meses[int(f.mes)-1]}: {pct(f.fill_rate_red)}"
                             for f in mensual.nsmallest(3, "fill_rate_red").itertuples())
    cpm = pd.read_csv(carpeta / "clases_por_mes.csv")
    desfavorables_sep_nov = int(cpm[(cpm.clase == "desfavorable") & cpm.mes.isin((9, 10, 11))].semanas.sum())
    lineas = ["# Análisis de riesgos con λ = 2.000.000", "", "Estado: **COMPLETO**.", "",
        "Se generaron dos trayectorias nuevas de 52 semanas, con las distribuciones vigentes del proyecto "
        "y semillas separadas para realidad y pronósticos. Cada política hereda cantidades y edades entre "
        "semanas. Solo el primer lunes de cada trayectoria parte del 10% de las capacidades. Se conservan "
        "zonas, rutas Held–Karp, 30 escenarios internos y tolerancia del 1%. λ se aplica al calendario "
        "y a los siete modelos diarios de cantidades. No se modificaron oferta y demanda en ±10%.", "",
        "## Clasificación después de simular", "",
        f"Se clasificaron las 104 semanas por el fill rate de red de la metodología: P20 = {pct(cortes['p20'])} "
        f"y P80 = {pct(cortes['p80'])}. Desfavorables: {cortes['conteos'].get('desfavorable', 0)}; "
        f"neutras: {cortes['conteos'].get('neutro', 0)}; favorables: {cortes['conteos'].get('favorable', 0)}. "
        "Los empates conservan la misma etiqueta. Las clases son relativas al desempeño de esta muestra; "
        "no son niveles clínicos ni sucesos con probabilidad anual del 20%.", "",
        "El caso base recibe las mismas realizaciones y conserva las etiquetas de la metodología. "
        "La comparación global utiliza todas las semanas. La comparación por clases está condicionada "
        "al servicio de la metodología y describe cómo se comporta el caso base en esas mismas semanas.", "",
        "## Costo y servicio", "",
        "El costo operacional excluye las penalizaciones terminal y matemática de equidad. El servicio "
        "semanal medio promedia 104 porcentajes; el servicio acumulado pondera por demanda.", "",
        "| Clase | Semanas | Costo base | Costo metodología | Ahorro | Servicio base | Servicio metodología |",
        "|---|---:|---:|---:|---:|---:|---:|"]
    for clase in ("total", "desfavorable", "neutro", "favorable"):
        g = r[r.clase == clase].set_index("politica")
        if g.empty:
            continue
        b, m = g.loc["caso_base"], g.loc["metodologia"]
        lineas.append(f"| {clase.capitalize()} | {int(m.semanas)} | {num(b.costo_operacional)} | "
                      f"{num(m.costo_operacional)} | {pct(1-m.costo_operacional/b.costo_operacional)} | "
                      f"{pct(b.fill_rate_red)} | {pct(m.fill_rate_red)} |")
    total = pares[pares.clase == "total"].iloc[0]
    g = r[r.clase == "total"].set_index("politica")
    b, m = g.loc["caso_base"], g.loc["metodologia"]
    verbo = "reduce" if m.costo_operacional <= b.costo_operacional else "aumenta"
    lineas += ["", f"La metodología tiene menor costo en {int(total.semanas_menor_costo)} semanas, "
               f"mayor servicio en {int(total.semanas_mayor_servicio)} e inferior servicio en "
               f"{int(total.semanas_menor_servicio)}. Las diferencias son pareadas por trayectoria y semana.", "",
               f"En el conjunto completo, la metodología {verbo} el costo medio en "
               f"{pct(abs(m.costo_operacional/b.costo_operacional-1))} respecto del caso base; "
               f"la diferencia de servicio es {dec(100*(m.fill_rate_red-b.fill_rate_red), True)} puntos porcentuales. "
               f"El servicio acumulado por demanda es {pct(m.fill_rate_acumulado)} frente a "
               f"{pct(b.fill_rate_acumulado)}. El peor hospital de la metodología es {m.peor_hospital}, "
               f"con {pct(m.fill_rate_peor_hospital)}; esta medida complementa el promedio de red.", "",
               f"Los meses con menor servicio medio son {meses_debiles}. "
               f"Entre septiembre y noviembre se concentran {desfavorables_sep_nov} de las "
               f"{cortes['conteos'].get('desfavorable', 0)} semanas clasificadas como desfavorables. "
               "Las clases se asignan por el resultado de cada semana, conservando la variación "
               "dentro de un mismo mes; los meses agrupan según la fecha del lunes.", "",
               "![Evolución semanal](evolucion_costo_servicio.png)", "",
               "![Clases por servicio y relación con el costo](clasificacion_servicio_costo.png)", "",
               "## Equidad y cola desfavorable", "",
               "| Política y grupo | Peor hospital | Servicio peor | Promedio 3 peores | Brecha | SJM | SJM sin atención |",
               "|---|---|---:|---:|---:|---:|---:|"]
    for f in r[r.clase.isin(("total", "desfavorable"))].itertuples():
        lineas.append(f"| {nombres_politica[f.politica]}, {f.clase} | {f.peor_hospital} | {pct(f.fill_rate_peor_hospital)} | "
                      f"{pct(f.fill_rate_tres_peores)} | {dec(100*f.brecha_hospitales)} pp | "
                      f"{pct(f.fill_rate_sjm)} | {int(f.semanas_sin_atencion_sjm)} |")
    v = h[(h.politica == "metodologia") & (h.clase == "total") & (h.hospital == m.peor_hospital)].iloc[0]
    lineas += ["", f"En {v.hospital}, la metodología registra {int(v.semanas_bajo_90)} semanas bajo "
               f"90%, {int(v.semanas_bajo_80)} bajo 80% y una racha máxima de "
               f"{int(v.racha_bajo_90)} semanas consecutivas bajo 90%. La mejora agregada coexiste "
               "con déficits locales, que el promedio de red puede ocultar.", "",
               "Los umbrales 80%, 90% y 95% son descriptivos. El detalle por hospital incluye "
               "semanas bajo cada umbral y rachas, cortadas al cambiar de trayectoria y ante semanas "
               "no incluidas en el grupo. La medida del peor hospital se calcula con demanda y faltantes "
               "acumulados del grupo, y puede corresponder a hospitales distintos según el grupo.", "",
               "| Grupo y política | Costo P95 | Costo medio peor 10% | Servicio P05 | Faltantes medios | Vencidos medios | Oferta no admitida |",
               "|---|---:|---:|---:|---:|---:|---:|"]
    for f in r[r.clase.isin(("total", "desfavorable"))].itertuples():
        lineas.append(f"| {f.clase}, {nombres_politica[f.politica]} | {num(f.costo_p95)} | {num(f.costo_peor_10pct)} | "
                      f"{pct(f.servicio_p05)} | {num(f.unidades_faltantes)} | {num(f.unidades_vencidas)} | "
                      f"{pct(f.oferta_no_admitida_acumulada)} |")
    lineas += ["", "![San José de Maipo](san_jose_de_maipo.png)", "",
               "## Control del efecto de λ en el entorno sin perturbaciones", "",
               "En la primera trayectoria se vuelve a correr λ = 0, en el mismo equipo, con las mismas "
               "realizaciones y sorteos internos. Este control se calcula sobre el año completo, "
               "independientemente de las clases obtenidas con λ = 2.000.000.", "",
               "| Período | Semanas | Costo λ = 0 | Costo λ elegido | Cambio costo | Cambio servicio |",
               "|---|---:|---:|---:|---:|---:|"]
    for f in controles.itertuples():
        periodo = "Año completo" if f.periodo == "todo_el_anio" else "Oferta semanal ≥ demanda"
        lineas.append(f"| {periodo} | {f.semanas} | {num(f.costo_comparador)} | {num(f.costo_metodologia)} | "
                      f"{pct(f.cambio_costo_relativo)} | {dec(f.diferencia_servicio_pp, True)} pp |")
    c = controles[controles.periodo == "todo_el_anio"].iloc[0]
    hc = pd.read_csv(carpeta / "control_lambda_hospitales.csv")
    hc = hc[hc.periodo == "todo_el_anio"]
    lineas += ["", f"En esta trayectoria de control, incorporar λ cambia el servicio del peor hospital "
               f"de {pct(c.fill_rate_peor_lambda0)} a {pct(c.fill_rate_peor_lambda_elegido)} y el de "
               f"San José de Maipo de {pct(c.fill_rate_sjm_lambda0)} a {pct(c.fill_rate_sjm_lambda_elegido)}. "
               f"El cambio observado de costo es {pct(c.cambio_costo_relativo)}. "
               + ("Se observa un costo adicional por incorporar la equidad incluso en el conjunto sin perturbaciones. "
                  if c.cambio_costo_relativo > 0 else "En esta trayectoria el costo medio no aumenta al incorporar la equidad. ")
               + "La comparación usa realizaciones y pronósticos comunes, con una única trayectoria de control.", "",
               f"En el detalle hospitalario, {int((hc.diferencia_servicio_pp < -1).sum())} hospitales "
               "reducen su servicio acumulado en más de un punto porcentual al incorporar λ. "
               "Este conteo descriptivo permite revisar cómo se redistribuye el servicio; el archivo "
               "`control_lambda_hospitales.csv` conserva los cambios de los 22 hospitales."]
    componentes = pd.read_csv(carpeta / "control_lambda_componentes.csv")
    componentes = componentes[componentes.periodo == "todo_el_anio"]
    nombres_componentes = {"costo_transporte": "Transporte", "costo_holding_banco": "Almacenamiento en banco",
        "costo_holding_hospitales": "Almacenamiento en hospitales", "costo_shortage": "Faltantes", "costo_wastage": "Vencimientos"}
    lineas += ["", "Descomposición del costo medio semanal del control (UM):", "",
               "| Componente | λ = 0 | λ elegido | Diferencia |", "|---|---:|---:|---:|"]
    for f in componentes.itertuples():
        lineas.append(f"| {nombres_componentes[f.componente]} | {num(f.lambda0)} | {num(f.lambda_elegido)} | {num(f.diferencia)} |")
    lineas.append(f"| Total operacional | {num(c.costo_comparador)} | {num(c.costo_metodologia)} | {num(c.diferencia_costo)} |")
    esfuerzo = pd.read_csv(carpeta / "esfuerzo_computacional.csv")
    lineas += ["", "La selección oferta ≥ demanda usa un dato exógeno semanal. Esa holgura agregada "
               "puede coexistir con escasez diaria, hospitalaria o restricciones de capacidad. Las "
               "diferencias pequeñas deben leerse junto con la tolerancia y los calendarios alternativos; "
               "un gap del 1% del objetivo no es un margen de equivalencia del costo operacional observado.", "",
               "## Sensibilidad del criterio y alcance", "",
               f"Una clasificación secundaria por costo operacional cambia la etiqueta de "
               f"{int((alterna.clase != alterna.clase_costo).sum())} de las 104 semanas. "
               "Se conserva el servicio como criterio principal predefinido. Las dos clasificaciones "
               "miden dimensiones distintas; no se combinaron mediante ponderadores elegidos después de observar resultados.", "",
               "Hay dos trayectorias anuales independientes, con 104 observaciones semanales dependientes "
               "por inventario y estacionalidad. Los percentiles y colas describen esta muestra. No se "
               "presentan intervalos t con 104 semanas supuestamente iid ni estimaciones precisas del "
               "riesgo entre años a partir de solo dos réplicas. El diseño conserva las familias "
               "ajustadas con 2022–2024, sin incorporar la mezcla pendiente para Traumatológico.", "",
               "La variación evaluada es la que generan esas distribuciones, con los supuestos vigentes "
               "de independencia entre días y hospitales. No se vuelven a ajustar distribuciones con "
               "los resultados ni se interpreta la clasificación relativa como una evaluación de todos "
               "los choques posibles. Los porcentajes del experimento anterior ±10% pertenecen a otro "
               "diseño; el control pareado con λ = 0 de esta evaluación es la comparación para atribuir "
               "los cambios a la política con equidad.", "",
               "Se ejecutaron 104 semanas de la metodología con λ, 104 del caso base y 52 del control "
               "λ = 0. La completitud y tolerancia se verifican antes de clasificar. El manifiesto, "
               "las realizaciones diarias y los estados por edad permiten reproducir y reanudar la evaluación."]
    lineas += ["", "## Esfuerzo y calidad de resolución", "",
               "Se completaron 156 calendarios y 1.092 modelos diarios de cantidades con la tolerancia "
               "configurada del 1%. El caso base no resuelve modelos de Gurobi. Los controles se "
               "refieren a la formulación con zonas fijas y al objetivo que incluye λ; no certifican "
               "un margen del 1% del costo operacional observado ni del problema sin zonas.", "",
               "| Política | Semanas | Tiempo medio (s) | P95 (s) | Máximo (s) | Suma de tiempos (h) |",
               "|---|---:|---:|---:|---:|---:|"]
    for f in esfuerzo.itertuples():
        lineas.append(f"| {nombres_politica[f.politica]} | {f.semanas} | {num(f.tiempo_medio_s)} | {num(f.tiempo_p95_s)} | "
                      f"{num(f.tiempo_maximo_s)} | {dec(f.suma_tiempos_s/3600)} |")
    lineas += ["", "Los tiempos abarcan el calendario y las siete resoluciones diarias de cada semana. "
               "Se ejecutaron hasta dos procesos simultáneos; el control puede ejecutarse solo al "
               "terminar las trayectorias principales. Las sumas pueden superponerse y no equivalen "
               "al tiempo total de reloj ni a un benchmark aislado entre políticas. La prueba de "
               "estabilidad que motivó 30 escenarios internos precede a la integración de λ; "
               "mantener ese número conserva el diseño del grupo, y su estabilidad con equidad "
               "requiere una comprobación adicional para una conclusión general."]
    (carpeta / "informe.md").write_text("\n".join(lineas)+"\n")
