import streamlit as st
from streamlit_gsheets import GSheetsConnection
import pandas as pd
from datetime import datetime

# Configuração básica do app
st.set_page_config(page_title="Controle de Combustível Pro", page_icon="⛽", layout="wide")
st.title("⛽ Controle de Combustível")

# Conexão com o Google Sheets
conn = st.connection("gsheets", type=GSheetsConnection)

COLUNAS_DADOS = ["Data", "Carro", "Combustivel", "Odometro", "Litros", "Preco_Litro", "Custo_Total", "Tanque_Cheio", "KM_Rodado", "Consumo_KML"]

def carregar_dados():
    try:
        df = conn.read(worksheet="Abastecimentos", ttl=0)
        if df.empty or len(df.columns) == 0:
            return pd.DataFrame(columns=COLUNAS_DADOS)
        for col in COLUNAS_DADOS:
            if col not in df.columns:
                df[col] = 0
        df = df.dropna(subset=['Data', 'Carro'])
        df['Data'] = pd.to_datetime(df['Data'], errors='coerce')
        df = df.dropna(subset=['Data'])
        df['Odometro'] = pd.to_numeric(df['Odometro'], errors='coerce').fillna(0).astype(int)
        df['Litros'] = pd.to_numeric(df['Litros'], errors='coerce').fillna(0.0)
        df['Preco_Litro'] = pd.to_numeric(df['Preco_Litro'], errors='coerce').fillna(0.0)
        df['Custo_Total'] = pd.to_numeric(df['Custo_Total'], errors='coerce').fillna(0.0)
        df['KM_Rodado'] = pd.to_numeric(df['KM_Rodado'], errors='coerce').fillna(0).astype(int)
        df['Consumo_KML'] = pd.to_numeric(df['Consumo_KML'], errors='coerce').fillna(0.0)
        df['Tanque_Cheio'] = df['Tanque_Cheio'].apply(lambda x: str(x).lower() in ['true', '1', 'sim', 'verdadeiro'])
        return df.sort_values(by=['Data', 'Odometro']).reset_index(drop=True)
    except Exception:
        return pd.DataFrame(columns=COLUNAS_DADOS)

def carregar_veiculos():
    try:
        df_v = conn.read(worksheet="Veiculos", ttl=0)
        if not df_v.empty and 'Nome' in df_v.columns:
            lista = df_v['Nome'].dropna().astype(str).tolist()
            if lista:
                return lista
    except Exception:
        pass
    return ["Carro 1", "Carro 2"]

def salvar_dados(df_salvar):
    try:
        df_export = df_salvar.copy()
        df_export['Data'] = df_export['Data'].astype(str)
        conn.update(worksheet="Abastecimentos", data=df_export)
        st.cache_data.clear()
        return True
    except Exception as e:
        st.error(f"Erro ao salvar na planilha: {e}")
        return False

def salvar_veiculos(lista_veiculos):
    try:
        df_v = pd.DataFrame({"Nome": lista_veiculos})
        conn.update(worksheet="Veiculos", data=df_v)
        st.cache_data.clear()
    except Exception as e:
        st.error(f"Erro ao salvar veículos na planilha: {e}")

df = carregar_dados()
lista_veiculos = carregar_veiculos()

# Abas principais
aba_novo, aba1, aba2, aba3, aba4 = st.tabs([
    "📝 Abastecer", 
    "📊 Relatórios", 
    "📅 Histórico", 
    "🚗 Veículos", 
    "🗑️ Apagar"
])

# ==========================================
# ABA 1: NOVO ABASTECIMENTO
# ==========================================
with aba_novo:
    st.subheader("📝 Registrar Novo Abastecimento")
    
    col_a, col_b = st.columns(2)
    with col_a:
        carro_selecionado = st.selectbox("Veículo", lista_veiculos)
        data = st.date_input("Data", datetime.now(), format="DD/MM/YYYY")
    with col_b:
        combustivel = st.selectbox("Combustível", ["Gasolina", "Etanol", "Diesel"])
        
        ultimo_km = 0
        if not df.empty and not df[df['Carro'] == carro_selecionado].empty:
            ultimo_km = int(df[df['Carro'] == carro_selecionado]['Odometro'].max())
        
        odometro = st.number_input(
            f"Odômetro Atual (Último: {ultimo_km} km)", 
            min_value=0, 
            value=ultimo_km, 
            step=1
        )

    col_c, col_d = st.columns(2)
    with col_c:
        preco_litro = st.number_input("Preço por Litro (R$)", min_value=0.0, step=0.01, format="%.2f")
    with col_d:
        custo = st.number_input("Valor Total Pago (R$)", min_value=0.0, step=1.0, format="%.2f")

    tanque_cheio = st.checkbox("✅ Completou o Tanque? (Tanque Cheio)", value=True)

    litros_calculados = custo / preco_litro if preco_litro > 0 else 0.0
    st.info(f"⛽ Quantidade abastecida: **{litros_calculados:.2f} Litros**")

    if st.button("💾 Salvar na Planilha Google", type="primary", use_container_width=True):
        if preco_litro <= 0 or custo <= 0 or odometro <= 0:
            st.error("⚠️ Preencha Odômetro, Preço por Litro e Valor Pago com valores maiores que zero!")
        elif ultimo_km > 0 and odometro <= ultimo_km:
            st.error(f"⚠️ O odômetro ({odometro} km) precisa ser maior que o anterior ({ultimo_km} km)!")
        else:
            km_rodado = 0
            consumo = 0.0
            
            if not df.empty:
                df_carro = df[df['Carro'] == carro_selecionado].reset_index(drop=True)
                if not df_carro.empty:
                    ultimo_odometro_geral = df_carro['Odometro'].max()
                    if odometro > ultimo_odometro_geral:
                        km_rodado = odometro - ultimo_odometro_geral
                    
                    df_tanque_cheio = df_carro[df_carro['Tanque_Cheio'] == True]
                    if not df_tanque_cheio.empty and tanque_cheio:
                        idx_ultimo_cheio = df_tanque_cheio.index[-1]
                        odometro_ultimo_cheio = df_carro.loc[idx_ultimo_cheio, 'Odometro']
                        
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
            
            df_atualizado = pd.concat([df, novo_registro], ignore_index=True)
            if salvar_dados(df_atualizado):
                st.success(f"✅ Abastecimento do **{carro_selecionado}** salvo no Google Sheets!")
                st.rerun()

# ==========================================
# ABA 2: RELATÓRIOS E CALCULADORA
# ==========================================
with aba1:
    st.subheader("📊 Painel de Desempenho")
    carro_filtro = st.selectbox("Selecione o veículo:", lista_veiculos, key="filtro_painel")
    df_filtrado = df[df['Carro'] == carro_filtro].copy() if not df.empty else pd.DataFrame()
    
    if not df_filtrado.empty:
        total_gasto = df_filtrado['Custo_Total'].sum()
        total_litros = df_filtrado['Litros'].sum()
        total_km = int(df_filtrado['KM_Rodado'].sum())
        custo_por_km = (total_gasto / total_km) if total_km > 0 else 0.0
        
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Total Gasto", f"R$ {total_gasto:,.2f}")
        col2.metric("KM Rodados", f"{total_km:,} km".replace(",", "."))
        col3.metric("Total Litros", f"{total_litros:,.1f} L")
        col4.metric("Custo por KM", f"R$ {custo_por_km:.2f}/km")
        
        st.divider()
        
        col_g1, col_g2 = st.columns(2)
        with col_g1:
            st.markdown("#### ⛽ Média de Consumo (km/L)")
            df_valid = df_filtrado[df_filtrado['Consumo_KML'] > 0]
            if not df_valid.empty:
                medias = df_valid.groupby('Combustivel')['Consumo_KML'].mean()
                st.bar_chart(medias)
                for comb, med in medias.items():
                    st.write(f"• **{comb}:** {med:.2f} km/L")
            else:
                st.info("A média aparecerá após o **2º tanque cheio**.")
                
        with col_g2:
            st.markdown("#### 📅 Gastos por Mês (R$)")
            df_filtrado['Mes_Ano'] = df_filtrado['Data'].dt.strftime('%Y-%m')
            gastos_mes = df_filtrado.groupby('Mes_Ano')['Custo_Total'].sum()
            st.bar_chart(gastos_mes)
    else:
        st.info(f"Nenhum dado cadastrado para **{carro_filtro}** ainda.")

    st.divider()
    with st.expander("🧮 Calculadora Rápida: Etanol ou Gasolina?"):
        c_eta, c_gas = st.columns(2)
        p_eta = c_eta.number_input("Preço do Etanol (R$)", min_value=0.0, step=0.01, format="%.2f", key="calc_eta")
        p_gas = c_gas.number_input("Preço da Gasolina (R$)", min_value=0.0, step=0.01, format="%.2f", key="calc_gas")
        if p_eta > 0 and p_gas > 0:
            relacao = p_eta / p_gas
            if relacao <= 0.70:
                st.success(f"✅ **Abasteça com ETANOL!** (Relação: {relacao*100:.0f}% — abaixo de 70%)")
            else:
                st.warning(f"⛽ **Abasteça com GASOLINA!** (Relação: {relacao*100:.0f}% — acima de 70%)")

# ==========================================
# ABA 3: HISTÓRICO
# ==========================================
with aba2:
    st.subheader("📅 Histórico Completo")
    carro_hist_filtro = st.selectbox("Filtrar por veículo:", ["Todos"] + lista_veiculos)
    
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
st.info("Nenhum abastecimento registrado.")

==========================================


ABA 4: GERENCIAR VEÍCULOS


==========================================

with aba3:
st.subheader("🚗 Meus Veículos")
col_v1, col_v2 = st.columns(2)
with col_v1:
novo_veiculo = st.text_input("Adicionar Novo Veículo (ex: Onix, Strada):")
if st.button("➕ Adicionar Veículo", use_container_width=True):
if novo_veiculo.strip() == "":
st.error("Digite um nome válido!")
elif novo_veiculo.strip() in lista_veiculos:
st.error("Este veículo já existe na lista!")
else:
lista_veiculos.append(novo_veiculo.strip())
salvar_veiculos(lista_veiculos)
st.success(f"Veículo '{novo_veiculo}' salvo na planilha!")
st.rerun()
with col_v2:
if len(lista_veiculos) > 1:
veiculo_remover = st.selectbox("Remover Veículo da Lista:", lista_veiculos)
if st.button("🗑️ Remover Veículo", use_container_width=True):
lista_veiculos.remove(veiculo_remover)
salvar_veiculos(lista_veiculos)
st.success(f"Veículo '{veiculo_remover}' removido!")
st.rerun()
st.write("📋 Veículos ativos: " + ", ".join(lista_veiculos))

==========================================


ABA 5: APAGAR REGISTROS


==========================================

with aba4:
st.subheader("🗑️ Apagar Registro Específico")
if not df.empty:
df_exibicao_del = df.copy()
df_exibicao_del['Data'] = df_exibicao_del['Data'].dt.strftime('%d/%m/%Y')
opcoes = [f"ID {idx} | {row['Carro']} - {row['Data']} - {row['Odometro']}km - R$ {row['Custo_Total']:.2f}" for idx, row in df_exibicao_del.iterrows()]
registro_para_deletar = st.selectbox("Selecione o registro para apagar:", opcoes)
if st.button("Apagar Registro Selecionado", type="primary"):
idx_deletar = int(registro_para_deletar.split(" ")[1])
df_restante = df.drop(idx_deletar).reset_index(drop=True)
if salvar_dados(df_restante):
st.success("Registro apagado da planilha!")
st.rerun()
else:
st.info("Nenhum registro para apagar.")
