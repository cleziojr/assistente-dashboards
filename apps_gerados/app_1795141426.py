import streamlit as st
import pandas as pd

st.set_page_config(page_title="Vendas por Categoria")
st.title("Vendas por Categoria")

dados = [{"categoria": "Alimentos", "valor_vendas": 12200.0}, {"categoria": "Eletrônicos", "valor_vendas": 65900.5}, {"categoria": "Móveis", "valor_vendas": 31600.0}, {"categoria": "Vestuário", "valor_vendas": 18400.0}]
df = pd.DataFrame(dados).set_index("categoria")

st.bar_chart(df["valor_vendas"], x_label="categoria", y_label="valor_vendas")
