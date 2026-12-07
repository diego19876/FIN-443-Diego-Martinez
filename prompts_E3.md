# Uso de IA · FIN443 E3 Parte B

## Entrada del estudiante

El estudiante aportó la prueba pública que comienza con «FIN443 - E3 Parte B: revise el contrato de su herramienta ANTES de entregar.» El original proporcionado quedó en `probar_mi_E3.R`. También estaban disponibles el enunciado, la base del examen, el orden de las métricas y las instrucciones de trabajo de FIN443. Se interpretó el conjunto como una solicitud para integrar y verificar la herramienta de la Parte B.

## Pedidos reconstruidos a partir de las fuentes

1. Integrar D4, D5 y D6 en un solo comando que lea la cartera de E3 por RUT, respete los parámetros oficiales y escriba treinta métricas en su orden. Se reutilizaron los módulos del curso en una carpeta temporal. Se cotejó el orden con `metricas_E3.csv` y se ejecutó el verificador con dos RUT.
2. Contrastar las cifras, independientemente del verificador. Se reconstruyeron las series desde los CSV en R y se aplicaron referencias separadas para riesgo, cobertura, bonos, inferencia y volatilidad.
3. Preparar el LEEME y el memo de una página con los resultados de la cartera seleccionada. Un generador tomó las cifras de los CSV, y una matriz registra su origen, unidades y línea de cálculo. Se compararon los VaR sobre los mismos días. El auditor detectó que quitar el signo negativo al texto de la caída de los bonos dejaba un signo distinto en la matriz. Se corrigió calculando explícitamente la magnitud de pérdida para el memo, manteniendo el cambio con signo en el CSV oficial.

Los tres pedidos enumerados son reconstrucciones del trabajo, no citas literales ni declaraciones de una verificación personal del estudiante. Los archivos ocultos del profesor quedan fuera de esta verificación.
