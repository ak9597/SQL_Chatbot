import streamlit as st
import os
import openai
import base64
from langchain_openai import ChatOpenAI
from langchain_community.utilities.sql_database import SQLDatabase
from langchain_experimental.sql import SQLDatabaseChain
from langchain.chains import create_sql_query_chain
from langchain.prompts import ChatPromptTemplate
from langchain.memory import ConversationBufferMemory
from sqlalchemy import create_engine, MetaData


def load_css():
    with open("styles.css", "r") as f:
        css = f"<style>{f.read()}</style>"
        st.markdown(css, unsafe_allow_html=True)

def img_to_base64(img_path):
    with open(img_path, "rb") as img_file:
        return base64.b64encode(img_file.read()).decode()

def connection_string():
   
    host=os.getenv('DB_HOST')
    database=os.getenv('DB_NAME')
    user=os.getenv('DB_UNAME')
    password=os.getenv('DB_PASSWORD')
    port = os.getenv('DB_PORT')

    connection_string = f"mysql+pymysql://{user}:{password}@{host}:{port}/{database}"
    db = SQLDatabase.from_uri(connection_string)
    engine = create_engine(connection_string)

    # Reflect the database schema
    metadata = MetaData()
    metadata.reflect(bind=engine)
    # Extract table names from the reflected metadata
    table_names = metadata.tables.keys()
    table_info = "\n    ".join(table_names)

    return db, table_info

def template_formation(table_info, input):

    dialect = "MySQL"

    PROMPT_SUFFIX = f"""Only use following tables in the database
    {table_info}

    Question: {input}"""

    _DEFAULT_TEMPLATE = f"""Given an input question, first create a syntactically correct {dialect} query to run, then look at the results of the query and return the answer in summarized format.
    Unless the user specifies in his/her question a specific number of examples he wishes to obtain, always limit your query to at most 50 results. You can order the results by a relevant column to return the most interesting examples in the database.
    Never query for all the columns from a specific table, only ask for a the few relevant columns given the question.
    Pay attention to use only the column names that you can see in the schema description. Be careful to not query for columns that do not exist. Also, pay attention to which column is in which table.
    Use the following format:
    Your answer should contain only the summary of the sql result. Don't show any sql query in the result.
    """

    return (
    _DEFAULT_TEMPLATE + PROMPT_SUFFIX
    )

def display_chat():
    # for message in st.session_state.chat_history:
    #     role = message['role']
    load_css()

    user_icon_path = "user_icon.png"
    user_base64 = img_to_base64(user_icon_path)
    
    ai_icon_path = "ai_icon.png"
    ai_base64 = img_to_base64(ai_icon_path)

    with chat_placeholder:
        for chat in st.session_state.chat_history:
            div = f"""
            <div class="chat-row 
                {'' if chat['role'] == 'ai' else 'row-reverse'}">
                <div class="chat-bubble
                    {'ai-bubble' if chat['role'] == 'ai' else 'human-bubble'}">
                    &#8203;{chat['content']}
                </div>
            </div>
            """
            st.markdown(div, unsafe_allow_html=True)
        

st.title('Chatbot Processing SQL Queries')

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

prompt = st.chat_input("Enter your question to query the database...")
# memory = ConversationBufferMemory(memory_key="history")
apiKey = os.getenv('APIKEY')
chat_placeholder = st.container()

if prompt:
    if "chat_history" in st.session_state:
        st.session_state.chat_history.append({"role": "user", "content": prompt})
    display_chat()

    with st.spinner("Operation in progress. Please wait..."):
        db, table_info = connection_string()
        template = template_formation(table_info, prompt)
        answer_prompt = ChatPromptTemplate.from_template(template)
        
        llm = ChatOpenAI(model="gpt-4", temperature=0, api_key= apiKey)
        
        db_chain = create_sql_query_chain(llm, db) #, use_query_checker=True, return_intermediate_steps=True)
        
        try:
            sql_runner = db_chain.invoke({'question':prompt})
            print(f'{sql_runner}')

            # final_output = json.loads(sql_runner['result'])

            if sql_runner:
                if "chat_history" in st.session_state:
                    st.session_state.chat_history.append({"role": "ai", "content": sql_runner['result']})

                display_chat()
            
        except Exception as e:
            with st.chat_message("ai"):
                st.write(f"There is an error with SQL Query: {str(e)}")
    