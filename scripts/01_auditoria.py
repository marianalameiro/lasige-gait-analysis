import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import os
from scipy.signal import butter, filtfilt, find_peaks

def filtro_passa_baixo(dados, frequencia_corte=3.0, fs=100.0, ordem=4):
    nyquist = 0.5 * fs
    corte_normalizado = frequencia_corte / nyquist
    b, a = butter(ordem, corte_normalizado, btype='low', analog=False)
    return filtfilt(b, a, dados)

def processar_marcha_profissional(caminho_csv):
    if not os.path.exists(caminho_csv): return None
    try:
        df = pd.read_csv(caminho_csv)
        df.columns = df.columns.str.strip()
        
        # 1. Magnitude Bruta
        col_x, col_y, col_z = 'Accel-X (g)', 'Accel-Y (g)', 'Accel-Z (g)'
        mag_bruta = np.sqrt(df[col_x]**2 + df[col_y]**2 + df[col_z]**2)
        
        # 2. Filtragem (Limpar o sinal)
        # Assumindo 100Hz de amostragem
        mag_filtrada = filtro_passa_baixo(mag_bruta, frequencia_corte=3.0, fs=100.0)
        
        # 3. Detecção de Picos (Passos)
        # Só conta picos que tenham uma altura mínima (evita ruído parado)
        distancia_minima = 40 # Mínimo de 0.4s entre passos
        picos, _ = find_peaks(mag_filtrada, height=np.mean(mag_filtrada) + 0.1 * np.std(mag_filtrada), distance=distancia_minima)
        
        passos_totais = len(picos)
        
        # 4. Cálculos de tempo
        df['Time'] = pd.to_datetime(df['Time'])
        duracao_min = (df['Time'].iloc[-1] - df['Time'].iloc[0]).total_seconds() / 60
        cadencia = passos_totais / duracao_min if duracao_min > 0 else 0

        # 5. Guardar gráfico comparativo (amostra)
        plt.figure(figsize=(12, 4))
        plt.plot(mag_bruta[:1000], alpha=0.3, label='Bruto', color='gray')
        plt.plot(mag_filtrada[:1000], label='Filtrado (Butterworth)', color='blue', linewidth=2)
        plt.plot(picos[picos < 1000], mag_filtrada[picos[picos < 1000]], "x", color='red', label='Passos')
        plt.title(f"Filtro Digital e Detecção de Passos - {os.path.basename(caminho_csv)}")
        plt.legend()
        
        nome_fig = os.path.join('resultados/figuras', os.path.basename(caminho_csv).replace('.csv', '_filtrado.png'))
        plt.savefig(nome_fig)
        plt.close()

        return {
            'Ficheiro': os.path.basename(caminho_csv),
            'Passos_Filtrados': passos_totais,
            'Cadência_Real': round(cadencia, 1),
            'Qualidade_Sinal': "Boa" if cadencia > 60 else "Baixa Atividade/Ruído"
        }
    except Exception as e:
        print(f"Erro: {e}")
        return None

if __name__ == '__main__':
    ficheiros = [
        'dados/raw/30837_trunk-freeliving.resampled-003.csv',
        'dados/raw/30837_leftwrist_freeliving.resampled-002.csv',
        'dados/raw/30837_rightwrist_freeliving.resampled-004.csv'
    ]
    print("🧹 Filtrando ruído e recalculando métricas...")
    resultados = [processar_marcha_profissional(f) for f in ficheiros if f]
    
    df_f = pd.DataFrame([r for r in resultados if r])
    df_f.to_csv('resultados/relatorio_filtrado.csv', index=False)
    print("\n✅ ANÁLISE PROFISSIONAL CONCLUÍDA!")
    print(df_f)
