# FIN443 · Herramienta de riesgo E3 Parte B

La herramienta estima pérdidas diarias y prueba la cobertura del VaR. También valora protección con opciones, mide el efecto de un movimiento de tasas, separa el exceso de retorno del alfa frente al mercado y compara pronósticos de volatilidad.

## Instalación y ejecución

Con Python 3.11 o posterior, desde la carpeta que contiene el código:

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requisitos_E3.txt
python3 herramienta_E3.py ../base_E3 <RUT> ../salida_E3
Rscript probar_mi_E3.R "python3 herramienta_E3.py" ../base_E3 <RUT>
```

En ambos comandos, sustituye `<RUT>` por un RUT que figure en la base, sin los signos `<` y `>`. R se requiere para el verificador del profesor. Descomprime los trece CSV originales del examen juntos en `../base_E3`. La herramienta lee `carteras_E3.csv`, toma las veinte posiciones asociadas al RUT y ejecuta las piezas D4, D5 y D6 en una copia temporal. Crea `../salida_E3/resultados_E3.csv` con las treinta métricas en orden oficial. Los originales quedan intactos. Los datos y resultados se mantienen fuera del repositorio.

## Verificación

Se ejecutó el script del profesor con el RUT de la entrega y otro de la base, en carpetas de salida nuevas. Se recalcularon en R las treinta métricas de la cartera de entrega, reconstruyendo desde las bases crudas el retorno total, el retorno de precio y el mercado equiponderado. D4 se contrastó con cuantiles y pruebas de cobertura en R. D5 se contrastó con un ajuste NSS por QR, valoración de flujos y raíz del collar. D6 se contrastó con una matriz Bartlett y recursiones independientes de varianza. Los resultados quedan expresados en las unidades del enunciado.

## Alcance y uso de IA

El VaR y ES dependen de la muestra y del régimen. La valoración de opciones es teórica y excluye costos de ejecución. El estrés de bonos desplaza toda la curva en paralelo. Alfa y QLIKE son resultados condicionados a la referencia y a los períodos del examen.

Se reutilizaron las soluciones propias D4, D5 y D6. Codex integró la selección de cartera y el ejecutable, preparó el recálculo de control y apoyó la redacción del memo y del guion. Consulta `prompts_E3.md` para ver la interacción, las comprobaciones y sus límites.
