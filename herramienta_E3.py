"""FIN443 E3. Ejecutar con carpeta de datos, RUT y carpeta de salida."""
import argparse
import csv
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import pandas as pd


BASES_D4 = (
    "maestro_emisores.csv", "precios_SCL.csv", "precios_NYC.csv",
    "tipo_cambio.csv", "eventos_corporativos.csv", "salidas_de_bolsa.csv",
)
PIEZAS = (
    ("desafio4.py", "riesgo.csv", ("parametros_riesgo.csv",), (
        "N_DIAS", "RET_ACUM", "VAR_HIST", "ES_HIST", "VAR_NORMAL", "ES_NORMAL",
        "BT_INCUMPL_HIST", "KUPIEC_PVALOR", "CHRIST_PVALOR_CC", "BETA_MERCADO",
    )),
    ("desafio5.py", "resultados_D5.csv", ("tasas_mercado.csv", "bonos_fondo.csv", "parametros_D5.csv"), (
        "R_T", "Q_DIVIDENDOS", "SIGMA_HIST", "BS_PUT", "PUT_DELTA", "COLLAR_K_CALL",
        "VALOR_BONOS", "DURACION_MOD", "CONVEXIDAD", "CAMBIO_SHOCK_REAL",
    )),
    ("desafio6.py", "resultados_D6.csv", ("tbill_3m.csv", "parametros_D6.csv"), (
        "T_CLASICO", "T_NW", "ALFA_ANUAL", "T_ALFA_NW", "GARCH_ALFA", "GARCH_BETA",
        "QLIKE_HIST", "QLIKE_EWMA", "QLIKE_GARCH", "MEJOR_MODELO",
    )),
)


def normalizar_rut(valor):
    limpio = re.sub(r"[.\s-]", "", valor).upper()
    if not re.fullmatch(r"[0-9]+[0-9K]", limpio):
        raise ValueError(f"Formato de RUT inválido: {valor}")
    return limpio


def seleccionar_cartera(archivo, rut):
    asignadas = pd.read_csv(archivo, dtype={"id": str, "rut": str}, keep_default_na=False)
    cartera = asignadas.loc[asignadas.rut.map(normalizar_rut) == normalizar_rut(rut),
                            ["id", "peso"]].copy()
    cartera["peso"] = pd.to_numeric(cartera.peso)
    if (len(cartera) != 20 or not cartera.id.is_unique or cartera.id.eq("").any()
            or not all(map(math.isfinite, cartera.peso))
            or not math.isclose(math.fsum(cartera.peso), 1, abs_tol=1e-8)):
        raise ValueError("El RUT debe tener 20 emisores distintos con pesos finitos que sumen 1")
    return cartera


def ejecutar_piezas(datos, cartera, temporal):
    scripts = Path(__file__).resolve().parent
    archivos = (*BASES_D4, *(a for _, _, insumos, _ in PIEZAS for a in insumos))
    for nombre in archivos:
        shutil.copyfile(datos / nombre, temporal / nombre)
    cartera.to_csv(temporal / "cartera.csv", index=False)
    resultados = []
    for script, nombre, _, metricas in PIEZAS:
        proceso = subprocess.run([sys.executable, str(scripts / script)], cwd=temporal)
        if proceso.returncode:
            raise ValueError(f"{script} terminó con código {proceso.returncode}")
        with (temporal / nombre).open(newline="", encoding="utf-8") as entrada:
            pieza = {fila["metrica"]: fila["valor"] for fila in csv.DictReader(entrada)}
        for metrica in metricas:
            valor = pieza[metrica]
            if not math.isfinite(float(valor)):
                raise ValueError(f"{script} produjo un valor no finito para {metrica}")
            resultados.append((metrica, valor))
    return resultados


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("carpeta_datos", type=Path)
    parser.add_argument("rut")
    parser.add_argument("carpeta_salida", type=Path)
    args = parser.parse_args()
    datos = args.carpeta_datos.resolve()
    salida = args.carpeta_salida.resolve()
    if salida == datos or datos in salida.parents:
        parser.error("La carpeta de salida debe quedar fuera de la carpeta de datos")
    try:
        cartera = seleccionar_cartera(datos / "carteras_E3.csv", args.rut)
        with TemporaryDirectory(prefix="fin443_e3_") as tmp:
            temporal = Path(tmp)
            resultados = ejecutar_piezas(datos, cartera, temporal)
        salida.mkdir(parents=True, exist_ok=True)
        with (salida / "resultados_E3.csv").open("w", newline="", encoding="utf-8") as archivo:
            writer = csv.writer(archivo)
            writer.writerow(("metrica", "valor"))
            writer.writerows(resultados)
    except (ValueError, OSError, KeyError, AttributeError) as error:
        parser.exit(1, f"Error E3: {error}\n")


if __name__ == "__main__":
    main()
