# Prompt de análise diária de SVM

Prompt usado para analisar as estatísticas diárias de SVM (pulso esquerdo e tronco).

Movement Magnitude Daily Analysis Prompt
Overall Instruction
You are given daily summary statistics of accelerometer-derived movement magnitude (SVM) across multiple hours and days.
Your task is to analyze the numerical movement statistics and identify the dominant activity behavior for each day.
Base your reasoning strictly on:
* Mean movement magnitude
* Variability (standard deviation)
* Maximum values (peaks)
* Total accumulated movement
* Relative intensity of peaks compared to the mean (optional: Max_ratio = SVM_max / SVM_mean)
* Presence of sustained high-movement periods
* Proportion of time in low vs high activity
Do NOT infer:
* Heart rate
* Stress
* Sleep stages
* Emotions
* Any physiological states
Activity Intensity Classes (based on SVM magnitude):
* Low activity: SVM_mean < 1.01
* Moderate activity: 1.01 ≤ SVM_mean < 1.05
* High activity: SVM_mean ≥ 1.05
Output Format
For each day, provide:
Predicted Class: <choose one: Low activity / Moderate activity / High activity>
Reasoning:
Explain your decision based only on the movement statistics, such as mean, variability, peaks, total movement, and sustained periods of activity. If relevant, mention the relative size of peaks compared to the mean. Base your reasoning conservatively and avoid over-interpreting small differences.
Example:
Day: 2019-07-09_14h
SVM_mean: 1.0001
Std: 0.0043
SVM_max: 1.0325
SVM_total: 360048.59
Predicted Class: Low activity
Reasoning: The mean SVM is very close to 1, with low variability and a maximum only slightly above the mean. This indicates mostly sedentary or very light movement throughout the day, without significant peaks or sustained high-intensity periods.
