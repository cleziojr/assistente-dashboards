import streamlit as st
import pandas as pd

st.set_page_config(page_title="Salário por Departamento (RH)")
st.title("Salário por Departamento (RH)")

dados = [{"departamento": "Engenharia", "salario": 49300}, {"departamento": "Financeiro", "salario": 23500}, {"departamento": "Marketing", "salario": 20200}, {"departamento": "Produto", "salario": 26000}, {"departamento": "RH", "salario": 9900}, {"departamento": "Vendas", "salario": 26700}]
df = pd.DataFrame(dados).set_index("departamento")

st.bar_chart(df["salario"], x_label="departamento", y_label="salario")
