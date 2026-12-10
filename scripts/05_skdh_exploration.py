import pandas as pd
import numpy as np

def exploracao_metricas_avancadas(ficheiro):
    df = pd.read_csv(ficheiro)
    df.columns = df.columns.str.strip()
    
    # Focamos na aceleração vertical (Z) para estabilidade
    acc_z = df['Accel-Z (g)'].values
    
    # Autocorrelação (Métrica chave do scikit-digital-health para regularidade)
    # Mede o quanto um passo é igual ao passo seguinte
    n = len(acc_z)
    acc_z_norm = (acc_z - np.mean(acc_z)) / np.std(acc_z)
    autocorr = np.correlate(acc_z_norm, acc_z_norm, mode='full')[n-1:]
    autocorr = autocorr / np.max(autocorr)
    
    # A regularidade é o valor do segundo pico da autocorrelação
    regularidade = np.partition(autocorr.flatten(), -2)[-2]

    print(f"\n--- EXPLORAÇÃO SCIKIT-DIGITAL-HEALTH (Wearables) ---")
    print(f"Módulo: Gait Quality / Estacionaridade")
    print(f"Regularidade do Passo (Autocorrelação): {regularidade:.3f}")
    
    if regularidade > 0.7:
        print("Resultado: Marcha altamente rítmica e previsível.")
    else:
        print("Resultado: Marcha com variabilidade rítmica (padrão wearable detectado).")

exploracao_metricas_avancadas('dados/raw/30837_trunk-freeliving.resampled-003.csv')
