"""FIN443 · Desafío 6. Ejecutar en la carpeta con los datos y cartera.csv."""
from math import erfc, floor, log, log1p, pi, sqrt
from statistics import NormalDist

import numpy as np
import pandas as pd


# Lector validado del D4, integrado para que la entrega sea autónoma.
def dias(columna, formato="%Y-%m-%d"):
    return pd.to_datetime(columna, format=formato).to_numpy(dtype="datetime64[D]").astype("int32")


def mapa_vigente(ticker, fecha, maestro):
    """Resolver intervalos inclusivos, incluso si se reutiliza un ticker."""
    maestro = maestro.sort_values(["ticker", "desde"])
    claves = maestro["ticker"].unique()
    indice = pd.Index(claves).get_indexer(ticker)
    id_emisor = np.full(len(fecha), -1, dtype="int32")
    for _, tramo in maestro.groupby(maestro.groupby("ticker").cumcount()):
        tabla = tramo.set_index("ticker").reindex(claves)
        idx = np.maximum(indice, 0)
        valido = (indice >= 0) & (fecha >= tabla.desde.to_numpy()[idx]) & (fecha <= tabla.hasta.to_numpy()[idx])
        if np.any(id_emisor[valido] >= 0):
            raise ValueError("Hay vigencias de ticker superpuestas")
        id_emisor[valido] = tabla.codigo.fillna(-1).to_numpy(dtype="int32")[idx[valido]]
    if np.any(id_emisor < 0):
        raise ValueError("Hay precios o eventos sin ticker vigente en el maestro")
    return id_emisor


def precios(archivo, bolsa, maestro, ultimo, pesos):
    scl = bolsa == "SCL"
    fecha, precio = ("fecha", "cierre") if scl else ("date", "close")
    p = pd.read_csv(archivo, sep=";" if scl else ",", decimal="," if scl else ".",
                    usecols=[fecha, "ticker", precio, "version"],
                    dtype={fecha: "category", "ticker": "category", "version": "int32"})
    n = len(p)
    calendario = dias(p[fecha].cat.categories, "%d/%m/%Y" if scl else "%Y-%m-%d")
    p[fecha] = calendario[p[fecha].cat.codes]
    # Ordenar por versión antes de elegir un registro por fecha y ticker.
    p = p.sort_values("version", kind="stable").drop_duplicates([fecha, "ticker"], keep="last")
    duplicados = n - len(p)
    id_emisor = mapa_vigente(p.ticker, p[fecha].to_numpy(), maestro[maestro.bolsa == bolsa])
    p = pd.DataFrame({"dia": p[fecha].to_numpy(), "id": id_emisor,
                      "precio": p[precio].to_numpy(), "scl": scl})
    post = p.dia.to_numpy() > ultimo[id_emisor]
    tardias = int(post.sum())
    # Guardar únicamente las filas necesarias para medir el efecto de ignorar las salidas.
    cartera_bruta = p.loc[pesos[id_emisor] != 0].copy()
    return p.loc[~post], cartera_bruta, calendario, (n, duplicados, tardias)


def retornos(p, calendario, tc, eventos, usar_splits=True, usar_div=True, usar_tc=True):
    p = p.sort_values(["id", "dia"], ignore_index=True)
    fecha = np.searchsorted(calendario, p.dia)
    ids = p.id.to_numpy()
    cierre = p.precio.to_numpy()
    x = np.where(p.scl, tc[fecha], 1) if usar_tc else np.ones(len(p))
    # Los eventos se aplican en la fecha de la fila actual y por emisor vigente.
    clave = ids.astype("int64") * len(calendario) + fecha
    fila = pd.Index(clave)
    actual = cierre / x
    numerador = actual.copy()
    if usar_splits:
        posiciones = fila.get_indexer(eventos["SPLIT"].index)
        hay = posiciones >= 0
        numerador[posiciones[hay]] *= eventos["SPLIT"].to_numpy()[hay]
    if usar_div:
        posiciones = fila.get_indexer(eventos["DIVIDENDO"].index)
        hay = posiciones >= 0
        numerador[posiciones[hay]] += eventos["DIVIDENDO"].to_numpy()[hay] / x[posiciones[hay]]
    seguidas = ids[1:] == ids[:-1]
    r = np.full(len(p), np.nan)
    r[1:] = np.where(seguidas, numerador[1:] / actual[:-1] - 1, np.nan)
    return fecha, ids, r


def construir_series(cart, auditar=False):
    m = pd.read_csv("maestro_emisores.csv", dtype=str)
    emisores = pd.Index(m.id.unique())
    m["codigo"] = emisores.get_indexer(m.id)
    m["desde"], m["hasta"] = dias(m.desde), dias(m.hasta.replace("9999-12-31", "2262-04-11"))
    posiciones = emisores.get_indexer(cart.id)
    if np.any(posiciones < 0) or not cart.id.is_unique or not np.isclose(cart.peso.sum(), 1):
        raise ValueError("Cartera debe tener emisores conocidos y únicos y pesos que sumen 1")
    pesos = np.zeros(len(emisores))
    pesos[posiciones] = cart.peso
    s = pd.read_csv("salidas_de_bolsa.csv", sep=";", decimal=",", dtype={"id": str})
    s = s.loc[s.id.isin(emisores)]
    sal_ids, sal_dias = emisores.get_indexer(s.id), dias(s.ultimo_dia)
    ultimo = np.full(len(emisores), np.iinfo("int32").max, dtype="int32")
    ultimo[sal_ids] = sal_dias
    scl, scl_cart, dias_scl, c_scl = precios("precios_SCL.csv", "SCL", m, ultimo, pesos)
    nyc, nyc_cart, dias_nyc, c_nyc = precios("precios_NYC.csv", "NYC", m, ultimo, pesos)
    calendario = np.union1d(dias_scl, dias_nyc)
    fx = pd.read_csv("tipo_cambio.csv", sep=";", decimal=",")
    tc_original = pd.Series(fx.clp_por_usd.to_numpy(), index=dias(fx.fecha, "%d-%m-%Y")).sort_index()
    tc = tc_original.reindex(calendario, method="ffill").to_numpy()
    if np.any(~np.isfinite(tc[np.searchsorted(calendario, dias_scl)])):
        raise ValueError("Falta un tipo de cambio anterior o igual al primer precio de Santiago")
    e = pd.read_csv("eventos_corporativos.csv", dtype={"ticker": str})
    e["dia"] = dias(e.fecha)
    e["id"] = mapa_vigente(e.ticker, e.dia.to_numpy(), m)
    en_calendario = e.dia.isin(calendario)
    e["clave"] = e.id.astype("int64") * len(calendario) + np.searchsorted(calendario, e.dia)
    eventos = {tipo: e.loc[en_calendario & (e.tipo == tipo)].groupby("clave").valor.agg(func)
               for tipo, func in [("SPLIT", "prod"), ("DIVIDENDO", "sum")]}
    fecha_salida = np.searchsorted(calendario, sal_dias, side="right")
    entra = fecha_salida < len(calendario)
    fs, si, rs = fecha_salida[entra], sal_ids[entra], s.retorno_final.to_numpy()[entra]
    n = len(calendario)
    mercado, cuenta, cartera = np.zeros(n), np.zeros(n), np.zeros(n)
    # Si un emisor cambia de bolsa, ordenar sus cotizaciones como una sola serie.
    compartidos = np.intersect1d(scl.id.unique(), nyc.id.unique())
    paneles = (scl, nyc)
    if compartidos.size:
        en_scl, en_nyc = scl.id.isin(compartidos), nyc.id.isin(compartidos)
        cruces = pd.concat([scl.loc[en_scl], nyc.loc[en_nyc]], ignore_index=True)
        if cruces.duplicated(["id", "dia"]).any():
            raise ValueError("Un emisor tiene dos cotizaciones vigentes en el mismo día")
        paneles = (scl.loc[~en_scl], nyc.loc[~en_nyc], cruces)
    for p in paneles:
        f, ids, r = retornos(p, calendario, tc, eventos)
        ok = np.isfinite(r)
        mercado += np.bincount(f[ok], weights=r[ok], minlength=n)
        cuenta += np.bincount(f[ok], minlength=n)
        ap = ok & (pesos[ids] != 0)
        cartera += np.bincount(f[ap], weights=r[ap] * pesos[ids[ap]], minlength=n)
    np.add.at(mercado, fs, rs)
    np.add.at(cuenta, fs, 1)
    np.add.at(cartera, fs, pesos[si] * rs)
    mercado = np.divide(mercado, cuenta, out=np.zeros(n), where=cuenta != 0)
    e_cart = e.loc[e.id.isin(posiciones)]
    calidad = dict(FILAS_SCL=c_scl[0], FILAS_NYC=c_nyc[0], DIAS_FONDO=n,
                   PARES_DUPLICADOS=c_scl[1] + c_nyc[1],
                   EMISORES_CON_CAMBIO_TICKER=int((m.groupby("id").ticker.nunique() > 1).sum()),
                   DIAS_FONDO_SIN_TC=int((~np.isin(calendario, tc_original.index)).sum()),
                   FILAS_POST_SALIDA=c_scl[2] + c_nyc[2],
                   SPLITS_CARTERA=int((e_cart.tipo == "SPLIT").sum()),
                   DIVIDENDOS_CARTERA=int((e_cart.tipo == "DIVIDENDO").sum()))
    escenarios = {}
    if auditar:
        p = pd.concat([scl_cart, nyc_cart], ignore_index=True)
        limpio = p.loc[p.dia.to_numpy() <= ultimo[p.id.to_numpy()]]
        for nombre, base, opciones in (
            ("sin_splits", limpio, {"usar_splits": False}),
            ("sin_dividendos", limpio, {"usar_div": False}),
            ("sin_conversion_usd", limpio, {"usar_tc": False}),
            ("sin_reglas_de_salida", p, {}),
        ):
            f, ids, r = retornos(base, calendario, tc, eventos, **opciones)
            ok = np.isfinite(r)
            alt = np.bincount(f[ok], weights=r[ok] * pesos[ids[ok]], minlength=n)
            if nombre != "sin_reglas_de_salida":
                np.add.at(alt, fs, pesos[si] * rs)
            escenarios[nombre] = alt
    return calendario.astype("datetime64[D]"), cartera, mercado, calidad, escenarios


def leer_tbill():
    tbill = pd.read_csv("tbill_3m.csv", dtype=str, keep_default_na=False)
    fechas = pd.to_datetime(tbill.DATE.str.strip(), format="%m/%d/%Y")
    tasas = pd.to_numeric(tbill.DTB3.str.strip().replace({".": np.nan, "": np.nan}))
    if fechas.isna().any() or fechas.duplicated().any() or np.isinf(tasas).any():
        raise ValueError("tbill_3m.csv contiene fechas vacías o duplicadas, o tasas infinitas")
    return pd.Series(tasas.to_numpy(), index=fechas, name="DTB3").sort_index()


def asignar_tasa(tbill, fechas):
    validas = tbill.dropna()
    anual_pct = validas.reindex(fechas, method="ffill").to_numpy()
    if not np.all(np.isfinite(anual_pct)):
        raise ValueError("Falta una cotización válida de DTB3 en o antes del primer día de muestra")
    dias_sin_tasa = int((~fechas.isin(validas.index)).sum())
    return anual_pct, dias_sin_tasa


def covarianza_bartlett(scores, rezagos):
    matriz = scores.T @ scores
    for j in range(1, rezagos + 1):
        cruzada = scores[j:].T @ scores[:-j]
        matriz += (1 - j / (rezagos + 1)) * (cruzada + cruzada.T)
    return matriz


def habilidad(r, mercado, rf):
    n = len(r)
    rezagos = floor(4 * (n / 100) ** (2 / 9))
    exceso = r - rf
    media = exceso.mean()
    t_clasico = media / (exceso.std(ddof=1) / sqrt(n))
    centrado = (exceso - media)[:, None]
    error_media_nw = sqrt(covarianza_bartlett(centrado, rezagos)[0, 0]) / n
    x = np.column_stack((np.ones(n), mercado - rf))
    coef, _, rango, _ = np.linalg.lstsq(x, exceso, rcond=None)
    if rango != 2:
        raise ValueError("El exceso de mercado no identifica una regresión con intercepto")
    residuo = exceso - x @ coef
    inversa = np.linalg.inv(x.T @ x)
    var_clasica = (residuo @ residuo / (n - 2)) * inversa
    scores = x * residuo[:, None]
    var_nw = inversa @ covarianza_bartlett(scores, rezagos) @ inversa
    t_nw = coef / np.sqrt(np.diag(var_nw))
    return {
        "N_IS": n, "MEDIA_EXCESO": media, "T_CLASICO": t_clasico,
        "NW_LAGS": rezagos, "T_NW": media / error_media_nw,
        "ALFA_ANUAL": 252 * coef[0], "BETA": coef[1],
        "T_ALFA_CLASICO": coef[0] / sqrt(var_clasica[0, 0]),
        "T_ALFA_NW": t_nw[0], "T_BETA_NW": t_nw[1],
    }


def logver(r2, varianza):
    return -0.5 * np.sum(log(2 * pi) + np.log(varianza) + r2 / varianza)


def ajustar_garch(r2, objetivo):
    a, b = np.meshgrid(np.arange(1, 31), np.arange(50, 99), indexing="ij")
    permitido = a + b <= 99
    a, b = a[permitido] / 100, b[permitido] / 100
    omega = (1 - a - b) * objetivo
    varianza = np.full(len(a), objetivo)
    acumulado = np.zeros(len(a))
    for choque in r2:
        acumulado += np.log(varianza) + choque / varianza
        varianza = omega + a * choque + b * varianza
    mejor = np.argmin(acumulado)
    return a[mejor], b[mejor]


def recursiva(r2, objetivo, a, b, omega):
    pronosticos = np.empty(len(r2) + 1)
    pronosticos[0] = objetivo
    for t, choque in enumerate(r2):
        pronosticos[t + 1] = omega + a * choque + b * pronosticos[t]
    return pronosticos


def kupiec(total, incumplimientos, prob):
    def verosimilitud(p):
        aciertos = total - incumplimientos
        return ((incumplimientos * log(p) if incumplimientos else 0)
                + (aciertos * log1p(-p) if aciertos else 0))

    lr = 2 * (verosimilitud(incumplimientos / total) - verosimilitud(prob))
    return erfc(sqrt(max(0, lr) / 2))


def volatilidad(r, n, par):
    ventana, nivel, lam = int(par.ventana), float(par.alfa), float(par["lambda"])
    if ventana < 2 or ventana > n or ventana != par.ventana:
        raise ValueError("La ventana histórica debe ser un entero entre 2 y N_IS")
    if not 0 < nivel < 1 or not 0 < lam < 1:
        raise ValueError("alfa de VaR y lambda deben estar estrictamente entre 0 y 1")
    objetivo = r[:n].var(ddof=1)
    if objetivo <= 0:
        raise ValueError("El retorno dentro de muestra debe tener varianza positiva")
    r2 = np.square(r)
    a, b = ajustar_garch(r2[:n], objetivo)
    garch = recursiva(r2, objetivo, a, b, (1 - a - b) * objetivo)
    rm = recursiva(r2, objetivo, 1 - lam, lam, 0)
    a4, b4 = float(par.garch_alfa_d4), float(par.garch_beta_d4)
    d4 = recursiva(r2[:n], objetivo, a4, b4, (1 - a4 - b4) * objetivo)
    hist = pd.Series(r).rolling(ventana).var(ddof=1).shift(1).to_numpy()[n:]
    fuera = np.column_stack((hist, rm[n:-1], garch[n:-1]))
    if np.any(fuera <= 0) or np.any(d4[:n] <= 0):
        raise ValueError("Un pronóstico no positivo impide calcular QLIKE o la log-verosimilitud")
    qlike = (np.log(fuera) + r2[n:, None] / fuera).mean(axis=0)
    umbral = NormalDist().inv_cdf(nivel) * np.sqrt(fuera[:, 2])
    incumplimientos = int(np.count_nonzero(-r[n:] > umbral))
    return {
        "GARCH_ALFA": a, "GARCH_BETA": b, "GARCH_PERSISTENCIA": a + b,
        "GARCH_VIDA_MEDIA": log(0.5) / log(a + b),
        "GARCH_LOGVER": logver(r2[:n], garch[:n]), "LOGVER_D4": logver(r2[:n], d4[:n]),
        "LOGVER_RM": logver(r2[:n], rm[:n]), "N_OOS": len(r) - n,
        "QLIKE_HIST": qlike[0], "QLIKE_EWMA": qlike[1], "QLIKE_GARCH": qlike[2],
        "MEJOR_MODELO": int(np.argmin(qlike)) + 1, "INCUMPL_GARCH_OOS": incumplimientos,
        "KUPIEC_PVALOR_GARCH_OOS": kupiec(len(r) - n, incumplimientos, 1 - nivel),
        "VOL_GARCH_SIGUIENTE": sqrt(252 * garch[-1]),
    }


def calcular(fechas, r, mercado, tbill, par):
    inicio, fin = pd.to_datetime([par.inicio, par.fin_estimacion], format="%Y-%m-%d")
    muestra = fechas >= inicio
    fechas = pd.DatetimeIndex(fechas[muestra])
    r, mercado = r[muestra], mercado[muestra]
    n = int((fechas <= fin).sum())
    if not 3 <= n < len(fechas):
        raise ValueError("Se requieren al menos tres días dentro de muestra y uno fuera de muestra")
    tasa_pct, dias_sin_tasa = asignar_tasa(tbill, fechas)
    resultados = habilidad(r[:n], mercado[:n], tasa_pct[:n] / (100 * 252))
    resultados.update(volatilidad(r, n, par))
    calidad = {
        "FILAS_TBILL": len(tbill), "TBILL_FALTANTES": int(tbill.isna().sum()),
        "DIAS_FONDO_SIN_TBILL": dias_sin_tasa, "RF_PROMEDIO_PCT": tasa_pct[:n].mean(),
    }
    return resultados, calidad


def main():
    par = pd.read_csv("parametros_D6.csv", dtype={"inicio": str, "fin_estimacion": str}).iloc[0]
    cart = pd.read_csv("cartera.csv", dtype={"id": str})
    tbill = leer_tbill()
    fechas, r, mercado, _, _ = construir_series(cart)
    resultados, calidad = calcular(fechas, r, mercado, tbill, par)
    if not np.isfinite(list(resultados.values()) + list(calidad.values())).all():
        raise ValueError("Se produjeron métricas o indicadores no finitos")
    for archivo, cabecera, valores in (
        ("resultados_D6.csv", "metrica", resultados), ("calidad_D6.csv", "indicador", calidad),
    ):
        pd.DataFrame(valores.items(), columns=[cabecera, "valor"], dtype=object).to_csv(
            archivo, index=False
        )


if __name__ == "__main__":
    main()
