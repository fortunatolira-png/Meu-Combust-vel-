import streamlit as st
import pandas as pd
from datetime import datetime
import os

# Configuração básica do app
st.set_page_config(page_title="Controle de Combustível", layout="wide")
st.title("⛽ Acompanhamento de Combustível")

# Arquivos para salvar os dados permanentemente
DATA_FILE = "dados_combustivel.csv"
VEICULOS_FILE = "dados_veiculos.csv"

def carregar_dados():
    colunas_padrao = ["Data", "Carro", "Combustivel", "Odometro", "Litros", "Preco_Litro", "Custo_Total", "Tanque_Cheio", "KM_Rodado", "Consumo_KML"]
    if os.path.exists(DATA_FILE):
        try:
            df = pd.read_csv(DATA_FILE)
            if 'Carro' not in df.columns:
                df['Carro'] = "Carro 1"
            for col in colunas_padrao:
                if col not in df.columns:
                    df[col] = 0
            df['Data'] = pd.to_datetime(df['Data'], errors='coerce')
            df = df.dropna(subset=['Data'])
            # Garante que Tanque_Cheio seja booleano
            df['Tanque_Cheio'] = df['Tanque_Cheio'].apply(lambda x: str(x).lower() in ['true', '1', 'sim'])
            return df.sort_values(by=['Data', 'Odometro']).reset_index(drop=True)
        except Exception as e:
            st.error(f"Erro ao ler arquivo de dados: {e}")
            return pd.DataFrame(columns=colunas_padrao)
    return pd.DataFrame(columns=colunas_padrao)

def carregar_veiculos():
    if os.path.exists(VEICULOS_FILE):
        try:
            lista = pd.read_csv(VEICULOS_FILE)['Nome'].astype(str).tolist()
            if lista:
                return lista
        except Exception:
            pass
    return ["Carro 1", "Carro 2"]

def salvar_dados(df):
    try:
        df.to_csv(DATA_FILE, index=False)
        return True
    except Exception as e:
        st.error(f"Erro ao salvar no arquivo: {e}")
        return False

def salvar_veiculos(lista_veiculos):
    try:
        pd.DataFrame({"Nome": lista_veiculos}).to_csv(VEICULOS_FILE, index=False)
    except Exception as e:
        st.error(f"Erro ao salvar veículos: {e}")

if 'lista_veiculos' not in st.session_state:
    st.session_state.lista_veiculos = carregar_veiculos()

df = carregar_dados()

# Abas do Aplicativo (Cadastro agora fica visível logo na tela inicial!)
aba_novo, aba1, aba2, aba3, aba4 = st.tabs([
    "📝 Novo Abastecimento", 
    "📊 Relatórios", 
    "📅 Histórico", 
    "🚗 Carros", 
    "🗑️ Apagar"
])

with aba_novo:
    st.subheader("📝 Registrar Abastecimento")
    carro_selecionado = st.selectbox("Selecione o Veículo", st.session_state.lista_veiculos)
    data = st.date_input("Data", datetime.now())
    combustivel = st.selectbox("Combustível", ["Gasolina", "Etanol", "Diesel"])
    
    # Mostra o último odômetro registrado para ajudar a não digitar errado
    ultimo_km = 0
    if not df.empty and not df[df['Carro'] == carro_selecionado].empty:
        ultimo_km = int(df[df['Carro'] == carro_selecionado]['Odometro'].max())
        st.caption(f"Último odômetro registrado para {carro_selecionado}: **{ultimo_km} km**")

    odometro = st.number_input("Odômetro Atual (KM)", min_value=0, value=ultimo_km, step=1)
    preco_litro = st.number_input("Preço por Litro (R$)", min_value=0.0, step=0.01, format="%.2f")
    custo = st.number_input("Valor Total Pago (R$)", min_value=0.0, step=1.0, format="%.2f")
    tanque_cheio = st.checkbox("Completou o Tanque? (Tanque Cheio)", value=True)

    litros_calculados = custo / preco_litro if preco_litro > 0 else 0.0
    st.info(f"⛽ Litros calculados: **{litros_calculados:.2f} L**")

    if st.button("Salvar Registro", type="primary", use_container_width=True):
        if preco_litro <= 0 or custo <= 0 or odometro <= 0:
            st.error("Por favor, preencha Odômetro, Preço por Litro e Valor Pago com valores maiores que zero!")
        elif ultimo_km > 0 and odometro <= ultimo_km:
            st.error(f"O odômetro atual ({odometro} km) deve ser maior que o último registrado ({ultimo_km} km)!")
        else:
            km_rodado = 0
            consumo = 0.0
            
            if not df.empty:
                df_carro = df[df['Carro'] == carro_selecionado].reset_index(drop=True)
                if not df_carro.empty:
                    ultimo_odometro_geral = df_carro['Odometro'].max()
                    if odometro > ultimo_odometro_geral:
                        km_rodado = odometro - ultimo_odometro_geral
                    
                    # Cálculo correto a partir do 2º tanque cheio (somando abastecimentos parciais no meio)
                    df_tanque_cheio = df_carro[df_carro['Tanque_Cheio'] == True]
                    if not df_tanque_cheio.empty and tanque_cheio:
                        idx_ultimo_cheio = df_tanque_cheio.index[-1]
                        odometro_ultimo_cheio = df_carro.loc[idx_ultimo_cheio, 'Odometro']
                        
                        # Soma os litros de todos os abastecimentos APÓS o último tanque cheio + o atual
                        litros_parciais = df_carro.loc[idx_ultimo_cheio + 1 :, 'Litros'].sum()
                        litros_totais_trecho = litros_parciais + litros_calculados
                        km_trecho = odometro - odometro_ultimo_cheio
                        
                        if litros_totais_trecho > 0 and km_trecho > 0:
                            consumo = km_trecho / litros_totais_trecho
                    
            novo_registro = pd.DataFrame([{
                "Data": str(data), 
                "Carro": carro_selecionado, 
                "Combustivel": combustivel, 
                "Odometro": odometro,
                "Litros": round(litros_calculados, 2), 
                "Preco_Litro": round(preco_litro, 2), 
                "Custo_Total": round(custo, 2),
                "Tanque_Cheio": tanque_cheio, 
                "KM_Rodado": km_rodado, 
                "Consumo_KML": round(consumo, 2)
            }])
            
            df = pd.concat([df, novo_registro], ignore_index=True)
            if salvar_dados(df):
                st.success(f"Abastecimento do {carro_selecionado} salvo com sucesso!")
                st.rerun()

with aba1:
    st.subheader("🔍 Filtrar Painel")
    carro_filtro = st.selectbox("Escolha o carro para ver o relatório:", st.session_state.lista_veiculos, key="filtro_painel")
    df_filtrado = df[df['Carro'] == carro_filtro] if not df.empty else pd.DataFrame()
    
    if not df_filtrado.empty:
        st.subheader(f"📈 Resumo Geral - {carro_filtro}")
        col1, col2, col3 = st.columns(3)
        col1.metric("Total Gasto", f"R$ {df_filtrado['Custo_Total'].sum():,.2f}")
        col2.metric("Total Litros", f"{df_filtrado['Litros'].sum():,.1f} L")
        col3.metric("KM Total Rodado", f"{int(df_filtrado['KM_Rodado'].sum())} km")
        
        st.subheader("Média de Consumo (A partir do 2º Tanque Cheio)")
        df_valid = df_filtrado[df_filtrado['Consumo_KML'] > 0]
        if not df_valid.empty:
            medias = df_valid.groupby('Combustivel')['Consumo_KML'].mean()
            st.bar_chart(medias)
            for comb, med in medias.items():
                st.write(f"**{comb}:** {med:.2f} km/L")
        else:
            st.info("A média aparecerá quando você registrar o SEGUNDO tanque cheio deste veículo.")
    else:
        st.info(f"Nenhum abastecimento cadastrado para o veículo: {carro_filtro}")

with aba2:
    st.subheader("📅 Histórico de Abastecimentos")
    carro_hist_filtro = st.selectbox("Filtrar histórico por veículo:", ["Todos"] + st.session_state.lista_veiculos)
    
    if not df.empty:
        df_exibicao = df.copy()
        df_exibicao['Data'] = df_exibicao['Data'].dt.strftime('%d/%m/%Y')
        df_exibicao['Tanque_Cheio'] = df_exibicao['Tanque_Cheio'].apply(lambda x: "Sim" if x else "Não")
        
        if carro_hist_filtro != "Todos":
            df_exibicao = df_exibicao[df_exibicao['Carro'] == carro_hist_filtro]
            
        st.dataframe(
            df_exibicao[["Data", "Carro", "Combustivel", "Odometro", "Preco_Litro", "Custo_Total", "Litros", "Tanque_Cheio", "KM_Rodado", "Consumo_KML"]], 
            use_container_width=True,
            hide_index=True
        )
    else:
        st.text("Nenhum registro encontrado.")

with aba3:
    st.subheader("🚗 Gerenciar Seus Veículos")
    novo_veiculo = st.text_input("Nome do Novo Veículo (ex: Fiat Uno, Honda Civic):")
    
    if st.button("Adicionar Veículo"):
        if novo_veiculo.strip() == "":
            st.error("Digite um nome válido para o carro!")
        elif novo_veiculo in st.session_state.lista_veiculos:
            st.error("Este veículo já está cadastrado!")
        else:
            st.session_state.lista_veiculos.append(novo_veiculo.strip())
            salvar_veiculos(st.session_state.lista_veiculos)
            st.success(f"Veículo '{novo_veiculo}' cadastrado com sucesso!")
            st.rerun()
            
    st.write("📋 **Carros cadastrados atualmente:**")
    for v in st.session_state.lista_veiculos:
        st.write(f"- {v}")

with aba4:
    st.subheader("🗑️ Remover Registros")
    if not df.empty:
        st.write("Selecione um registro abaixo para apagar permanentemente:")
        df_exibicao_del = df.copy()
        df_exibicao_del['Data'] = df_exibicao_del['Data'].dt.strftime('%d/%m/%Y')
        
        opcoes = [f"ID {idx} | {row['Carro']} - {row['Data']} - {row['Odometro']}km - R$ {row['Custo_Total']:.2f}" for idx, row in df_exibicao_del.iterrows()]
        registro_para_deletar = st.selectbox("Escolha o abastecimento:", opcoes)
        
        if st.button("Apagar Registro Selecionado", type="primary"):
            idx_deletar = int(registro_para_deletar.split(" ")[1])
            df = df.drop(idx_deletar).reset_index(drop=True)
            if salvar_dados(df):
                st.success("Registro removido com sucesso!")
                st.rerun()
    else:
        st.info("Nenhum dado para remover.")
