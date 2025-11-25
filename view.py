# ==============================================
from flask import Flask, request, jsonify, send_from_directory, send_file
from flask_cors import CORS
from fpdf import FPDF
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import fdb
import jwt
import re
import os
import logging
import datetime
# ----------------------------------------------
#  CONFIGURAÇÕES GERAIS DO APLICATIVO
# ----------------------------------------------
app = Flask(__name__)  # Cria a aplicação Flask
app.config['SECRET_KEY'] = 'sua_chave_secreta_aqui'  # Chave secreta para geração de tokens JWT
CORS(app, resources={r"/*": {"origins": "*"}})  # Permite CORS (origem cruzada) em todas as rotas

UPLOAD_FOLDER = 'static/imagens'  # Pasta padrão para upload de imagens
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}  # Extensões permitidas para upload
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER  # Configuração do Flask para pasta de upload
# ----------------------------------------------
#  FUNÇÕES AUXILIARES
# ----------------------------------------------
def allowed_file(filename):
    """Verifica se a extensão do arquivo é permitida ex: jpg, pdf etc."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS
    # Retorna True se a extensão do arquivo estiver na lista permitida
def get_db_connection():
    """Cria e retorna a conexão com o banco Firebird."""
    return fdb.connect(
        dsn=r'localhost:C:\Users\Aluno\Desktop\AUTOPRIME.FDB',  # DSN com caminho do banco
        user='SYSDBA',  # Usuário do banco
        password='sysdba',  # Senha do banco
        charset='UTF8'  # Define charset UTF-8 para a conexão
    )
def validar_senha(senha):
    """Valida se a senha atende aos requisitos mínimos."""
    # Senha deve ter pelo menos 8 caracteres, uma letra maiúscula, um número e um símbolo
    return (
        len(senha) >= 8
        and re.search(r'[A-Z]', senha)
        and re.search(r'[0-9]', senha)
        and re.search(r'[\W_]', senha)
    )
def generate_token(user_id, email):
    """Gera token JWT com validade de 1 hora."""
    payload = {
        'user_id': user_id,
        'email': email,
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=1)  # Expira em 1 hora
    }
    token = jwt.encode(payload, app.config['SECRET_KEY'], algorithm='HS256')  # Gera token JWT
    # Retorna token no formato string (pyjwt retorna bytes em algumas versões)
    return token.decode('utf-8') if isinstance(token, bytes) else token
def dict_from_row(cursor, row):
    """Converte uma linha SQL em dicionário."""
    columns = [col[0].lower() for col in cursor.description]  # Obtém nomes das colunas
    return dict(zip(columns, row))  # Junta nomes das colunas com valores da linha
# ----------------------------------------------
# 🖼 ROTA PARA SERVIR IMAGENS
# ----------------------------------------------
@app.route('/static/imagens/<filename>')
def imagens(filename):
    """
     GET /static/imagens/<filename>
    Serve imagens armazenadas na pasta /static/imagens.
    Parâmetro:
        - filename: nome do arquivo.
    Retorna:
        - A imagem requisitada.
    """
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)
    # Retorna arquivo da pasta configurada para download ou visualização no navegador
@app.route('/uploads/<path:filename>')
def serve_image(filename):
    directory = os.path.join(app.root_path, 'static', 'imagens', 'produto')
    return send_from_directory(directory, filename)
# ============================================================
#  ROTAS DE USUÁRIOS
# ============================================================
@app.route('/cadastro', methods=['GET'])
def lista_usuario():
    """
    👥 GET /cadastro
    Retorna todos os usuários cadastrados no sistema.
    Retorna:
        - Lista JSON com id, nome, email, cargo e status ativo.
    """
    con = get_db_connection()  # Abre conexão com o banco
    cur = con.cursor()
    cur.execute("SELECT ID_CADASTRO, NOME, EMAIL, CARGO, ATIVO FROM CADASTRO")  # Busca usuários
    usuarios = [dict_from_row(cur, u) for u in cur.fetchall()]  # Converte resultado em lista de dicionários
    cur.close()
    con.close()
    return jsonify({'mensagem': 'Lista de usuários', 'cadastro': usuarios})  # Retorna JSON com usuários
@app.route('/cadastro', methods=['POST'])
def criar_usuario():
    """
    658tr📝 POST /cadastro4
    Cadastra um novo usuário.
    JSON esperado:
        {
            "nome": "Fulano",
            "email": "fulano@email.com",
            "cargo": "Administrador",
            "senha": "Senha@123"
        }
    Retorna:
        - Mensagem de sucesso ou erro.
    """
    data = request.get_json()  # Recebe dados JSON do cliente
    nome, email, cargo, senha = data.get('nome'), data.get('email'), data.get('cargo'), data.get('senha')

    if not validar_senha(senha):  # Valida senha com a função auxiliar
        return jsonify({"error": "Senha fraca: mínimo 8 caracteres, 1 maiúscula, 1 número e 1 símbolo."}), 400

    con = get_db_connection()
    cursor = con.cursor()
    cursor.execute("SELECT 1 FROM CADASTRO WHERE EMAIL = ?", (email,))  # Verifica se email já existe
    if cursor.fetchone():
        cursor.close()
        con.close()
        return jsonify({"error": "Usuário já cadastrado"}), 400

    senha_hash = generate_password_hash(senha, method='pbkdf2:sha256')  # Cria hash da senha para segurança
    cursor.execute("""
        INSERT INTO CADASTRO (NOME, EMAIL, CARGO, SENHA, ATIVO)
        VALUES (?, ?, ?, ?, ?)
    """, (nome, email, cargo, senha_hash, 1))  # Insere novo usuário com status ativo=1
    con.commit()
    cursor.close()
    con.close()
    return jsonify({'mensagem': 'Usuário cadastrado com sucesso!'}), 201  # Resposta de criação ok
@app.route('/edit_cadastro', methods=['PUT'])
def editar_usuario():
    """
    ✏️ PUT /edit_cadastro
    Atualiza dados de um usuário existente.
    JSON esperado:
        {
            "id_cadastro": 1,
            "nome": "Novo Nome",
            "email": "novo@email.com",
            "ativo": 1
        }
    Retorna:
        - Mensagem de sucesso ou erro.
    """
    data = request.get_json()
    id_cadastro = data.get('id_cadastro')  # ID obrigatório para atualizar

    if not id_cadastro:
        return jsonify({"error": "ID obrigatório"}), 400

    con = get_db_connection()
    cursor = con.cursor()
    cursor.execute("SELECT ID_CADASTRO FROM CADASTRO WHERE ID_CADASTRO = ?", (id_cadastro,))  # Verifica se usuário existe
    if not cursor.fetchone():
        cursor.close()
        con.close()
        return jsonify({"error": "Usuário não encontrado"}), 404

    campos, valores = [], []
    # Percorre campos que podem ser atualizados e prepara a query
    for campo in ["nome", "email", "cargo", "senha", "ativo"]:
        valor = data.get(campo)
        if valor is not None:
            if campo == "senha":
                if not validar_senha(valor):
                    return jsonify({"error": "Senha inválida"}), 400
                valor = generate_password_hash(valor, method='pbkdf2:sha256')  # Atualiza senha com hash
            campos.append(f"{campo.upper()} = ?")
            valores.append(valor)

    if not campos:
        return jsonify({"error": "Nenhum campo para atualizar"}), 400

    valores.append(id_cadastro)  # Valor do WHERE da query
    sql = f"UPDATE CADASTRO SET {', '.join(campos)} WHERE ID_CADASTRO = ?"
    cursor.execute(sql, tuple(valores))  # Executa atualização no banco
    con.commit()
    cursor.close()
    con.close()
    return jsonify({"mensagem": "Cadastro atualizado com sucesso!"}), 200
@app.route('/cadastro/nome/<nome>', methods=['GET'])
def buscar_usuario_por_nome(nome):
    con = get_db_connection()
    cur = con.cursor()

    # Comparação case-insensitive no Firebird
    cur.execute("""
        SELECT ID_CADASTRO, NOME, EMAIL, CARGO, ATIVO
        FROM CADASTRO
        WHERE UPPER(NOME) LIKE UPPER(?)
    """, ('%' + nome + '%',))

    usuarios = [dict_from_row(cur, u) for u in cur.fetchall()]
    cur.close()
    con.close()

    if not usuarios:
        return jsonify({"mensagem": "Nenhum usuário encontrado com esse nome."}), 404

    return jsonify({
        "mensagem": "Usuários encontrados",
        "cadastro": usuarios
    }), 200
@app.route('/login', methods=['POST'])
def login():
    """
     POST /login
    Realiza login e gera token JWT.
    JSON esperado:
        {
            "email": "fulano@email.com",
            "senha": "Senha@123"
        }
    Retorna:
        - Dados do usuário e token JWT.
    """
    try:
        data = request.get_json(force=True)
        email, senha = data.get('email'), data.get('senha')

        con = get_db_connection()
        cursor = con.cursor()
        cursor.execute("""
            SELECT ID_CADASTRO, NOME, EMAIL, CARGO, ATIVO, SENHA, TENTATIVAS_LOGIN
            FROM CADASTRO WHERE EMAIL = ?
        """, (email,))
        row = cursor.fetchone()

        if not row:
            return jsonify({"error": "Email não encontrado"}), 404

        usuario = dict_from_row(cursor, row)

        if int(usuario['ativo']) == 0:
            return jsonify({"error": "Conta inativa"}), 403

        if check_password_hash(usuario['senha'], senha):  # Verifica senha
            cursor.execute("UPDATE CADASTRO SET TENTATIVAS_LOGIN = 0 WHERE ID_CADASTRO = ?", (usuario['id_cadastro'],))
            con.commit()
            token = generate_token(usuario['id_cadastro'], email)  # Gera token JWT
            return jsonify({
                "mensagem": "Login realizado com sucesso!",
                "id_cadastro": usuario['id_cadastro'],
                "nome": usuario['nome'],
                "cargo": usuario['cargo'],
                "token": token
            }), 200
        else:
            # Incrementa tentativas de login e bloqueia após 3
            novas_tentativas = (usuario.get('tentativas_login') or 0) + 1
            if novas_tentativas >= 3:
                cursor.execute("UPDATE CADASTRO SET TENTATIVAS_LOGIN = ?, ATIVO = 0 WHERE ID_CADASTRO = ?",
                               (novas_tentativas, usuario['id_cadastro']))
                con.commit()
                return jsonify({"error": "Conta bloqueada após 3 tentativas"}), 403
            else:
                cursor.execute("UPDATE CADASTRO SET TENTATIVAS_LOGIN = ? WHERE ID_CADASTRO = ?",
                               (novas_tentativas, usuario['id_cadastro']))
                con.commit()
                return jsonify({"error": f"Senha incorreta. {3 - novas_tentativas} tentativa(s) restante(s)."}), 401

    except Exception as e:
        logging.error(f"Erro no login: {str(e)}")  # Log de erros no servidor
        return jsonify({"error": "Erro interno no servidor"}), 500

    finally:
        if cursor: cursor.close()
        if con: con.close()
# ============================================================
# 🛍 ROTAS DE PRODUTOS (CRUD COMPLETO)
# ============================================================
@app.route('/produtos', methods=['GET'])
def lista_produtos():
    """
     GET /produtos
    Retorna todos os produtos cadastrados.
    Retorna:
        - Lista de produtos (JSON)
    """
    con = get_db_connection()
    cursor = con.cursor()
    cursor.execute("SELECT ID, NOME, DESCRICAO, MARCA, PRECO, ACABAMENTO, IMAGEM, ID_VENDEDOR FROM PRODUTOS")
    produtos = [dict_from_row(cursor, p) for p in cursor.fetchall()]  # Transforma resultados em lista de dicionários
    cursor.close()
    con.close()
    return jsonify({'mensagem': 'Lista de produtos', 'produtos': produtos})
@app.route('/produto/<int:id>', methods=['GET'])
def buscar_produto_id(id):
    """
    🔍 GET /produto/<id>
    Busca um produto pelo ID.
    Retorna:
        - Dados do produto ou erro se não encontrado.
    """
    con = get_db_connection()
    cursor = con.cursor()
    cursor.execute("SELECT ID, NOME, DESCRICAO, PRECO, MARCA, IMAGEM FROM PRODUTOS WHERE ID = ?", (id,))
    row = cursor.fetchone()
    cursor.close()
    con.close()

    if not row:
        return jsonify({'erro': 'Produto não encontrado'}), 404

    return jsonify({'mensagem': 'Produto encontrado', 'produto': dict_from_row(cursor, row)}), 200
@app.route('/produto', methods=['POST'])
def criar_produto():
    """
    POST /produto
    Cadastra um novo produto.
    Form-data esperado:
        - nome, descricao, preco, acabamento, marca, id_vendedor, imagem
    Retorna:
        - ID do produto e mensagem de sucesso.
    """
    nome = request.form.get('nome')
    descricao = request.form.get('descricao')
    preco = request.form.get('preco')
    acabamento = request.form.get('acabamento')
    marca = request.form.get('marca')
    id_vendedor = request.form.get('id_vendedor')
    file = request.files.get('imagem')

    # 🚨 Validação dos campos obrigatórios
    if not nome:
        return jsonify({"erro": "O campo 'nome' é obrigatório."}), 400
    if not preco:
        return jsonify({"erro": "O campo 'preco' é obrigatório."}), 400
    if not id_vendedor:
        return jsonify({"erro": "O campo 'id_vendedor' é obrigatório."}), 400

    imagem = None
    con = get_db_connection()
    cursor = con.cursor()

    # Verifica se produto já existe
    cursor.execute("SELECT 1 FROM PRODUTOS WHERE NOME = ?", (nome,))
    if cursor.fetchone():
        cursor.close()
        con.close()
        return jsonify({"erro": "Produto já cadastrado."}), 400

    # Insere o produto
    cursor.execute("""
        INSERT INTO PRODUTOS (NOME, DESCRICAO, PRECO, ACABAMENTO, MARCA, ID_VENDEDOR)
        VALUES (?, ?, ?, ?, ?, ?) RETURNING ID
    """, (nome, descricao, preco, acabamento, marca, id_vendedor))
    produto_id = cursor.fetchone()[0]

    # Salva imagem (se houver)
    if file and allowed_file(file.filename):
        extensao = os.path.splitext(file.filename)[1]
        nome_imagem = f"{produto_id}{extensao}"
        pasta_destino = os.path.join(app.config['UPLOAD_FOLDER'], "produto")
        os.makedirs(pasta_destino, exist_ok=True)
        caminho = os.path.join(pasta_destino, nome_imagem).replace("\\", "/")
        file.save(caminho)
        imagem = f"produto/{nome_imagem}"
        cursor.execute("UPDATE PRODUTOS SET IMAGEM = ? WHERE ID = ?", (imagem, produto_id))

    con.commit()
    cursor.close()
    con.close()

    return jsonify({'mensagem': 'Produto cadastrado com sucesso!', 'produto_id': produto_id}), 201
@app.route('/produto/edit/<int:id>', methods=['PUT'])
def editar_produto(id):
    """
    Atualiza informações de um produto existente.
    """
    try:
        data = request.form
        id_produto = id  # O ID é obtido da URL

        if not id_produto:
            return jsonify({"error": "ID obrigatório"}), 400

        con = get_db_connection()
        cursor = con.cursor()

        cursor.execute("SELECT ID FROM PRODUTOS WHERE ID = ?", (id_produto,))  # Verifica existência do produto
        if not cursor.fetchone():
            cursor.close()
            con.close()
            return jsonify({"error": "Produto não encontrado"}), 404

        campos, valores = [], []
        # Campos passíveis de atualização via form-data
        for campo in ["nome", "descricao", "preco", "acabamento", "marca"]:
            valor = data.get(campo)
            if valor:
                campos.append(f"{campo.upper()} = ?")
                valores.append(valor)

        file = request.files.get('imagem')
        if file and allowed_file(file.filename):  # Se nova imagem enviada e válida, salva e atualiza campo
            extensao = os.path.splitext(file.filename)[1]
            nome_imagem = f"{id_produto}{extensao}"
            pasta_destino = os.path.join(app.config['UPLOAD_FOLDER'], "produto")
            os.makedirs(pasta_destino, exist_ok=True)
            caminho = os.path.join(pasta_destino, nome_imagem).replace("\\", "/")
            file.save(caminho)
            imagem = f"produto/{nome_imagem}"
            campos.append("IMAGEM = ?")
            valores.append(imagem)

        if not campos:
            return jsonify({"error": "Nenhum campo para atualizar"}), 400

        valores.append(id_produto)
        sql = f"UPDATE PRODUTOS SET {', '.join(campos)} WHERE ID = ?"
        cursor.execute(sql, tuple(valores))  # Atualiza o produto no banco
        con.commit()

        cursor.close()
        con.close()
        return jsonify({"mensagem": "Produto atualizado com sucesso!"}), 200

    except Exception as e:
        logging.error(f"Erro ao atualizar produto: {str(e)}")
        return jsonify({"error": "Erro interno no servidor"}), 500
@app.route('/produto/imagem/edit/<int:id>', methods=['PUT'])
def editar_imagem_produto(id):
    """
    ✏️ PUT /produto/imagem/edit/<id>
    Atualiza a imagem de um produto existente.
    Form-data esperado:
        - imagem (arquivo de imagem)
    Retorna:
        - Mensagem de sucesso ou erro.
    """
    file = request.files.get('imagem')
    if not file or not allowed_file(file.filename):  # Verifica se envio da imagem é válido
        return jsonify({"error": "Imagem inválida ou não enviada."}), 400

    con = get_db_connection()
    cursor = con.cursor()

    cursor.execute("SELECT ID FROM PRODUTOS WHERE ID = ?", (id,))
    if not cursor.fetchone():
        cursor.close()
        con.close()
        return jsonify({"error": "Produto não encontrado"}), 404

    extensao = os.path.splitext(file.filename)[1]  # Pega extensão original
    nome_imagem = f"{id}{extensao}"  # Nomeia arquivo imagem com ID do produto
    pasta_destino = os.path.join(app.config['UPLOAD_FOLDER'], "produto")
    os.makedirs(pasta_destino, exist_ok=True)
    caminho = os.path.join(pasta_destino, nome_imagem).replace("\\", "/")
    file.save(caminho)  # Salva imagem no servidor

    imagem = f"produto/{nome_imagem}"  # Caminho relativo para banco
    cursor.execute("UPDATE PRODUTOS SET IMAGEM = ? WHERE ID = ?", (imagem, id))  # Atualiza registro do produto
    con.commit()

    cursor.close()
    con.close()

    return jsonify({"mensagem": "Imagem do produto atualizada com sucesso!"}), 200
@app.route('/produto/<int:id>', methods=['DELETE'])
def remover_produto(id):
    """
    🗑️ DELETE /produto/<id>
    Remove um produto pelo ID.
    Retorna:
        - Mensagem de sucesso ou erro.
    """
    con = get_db_connection()
    cursor = con.cursor()
    cursor.execute("SELECT ID FROM PRODUTOS WHERE ID = ?", (id,))
    if not cursor.fetchone():
        cursor.close()
        con.close()
        return jsonify({"error": "Produto não encontrado"}), 404

    cursor.execute("DELETE FROM PRODUTOS WHERE ID = ?", (id,))
    con.commit()
    cursor.close()
    con.close()
    return jsonify({"mensagem": "Produto removido com sucesso!"}), 200
@app.route('/produto/mais_vendido', methods=['GET'])
def produtos_mais_vendidos():
    """
    🔥 GET /produto/mais_vendido
    Retorna os 3 produtos mais vendidos com base na tabela VENDAS.
    """

    con = get_db_connection()
    cursor = con.cursor()

    query = """
        SELECT FIRST 3
            P.ID,
            P.NOME,
            P.DESCRICAO,
            P.MARCA,
            P.PRECO,
            P.IMAGEM,
            SUM(V.QUANTIDADE) AS TOTAL_VENDIDO
        FROM VENDAS V
        JOIN PRODUTOS P ON P.ID = V.ID_PRODUTO
        GROUP BY 
            P.ID, P.NOME, P.DESCRICAO, P.MARCA, P.PRECO, P.IMAGEM
        ORDER BY TOTAL_VENDIDO DESC
    """

    cursor.execute(query)
    rows = cursor.fetchall()

    if not rows:
        cursor.close()
        con.close()
        return jsonify({"mensagem": "Nenhuma venda encontrada"}), 404

    produtos = []
    for row in rows:
        produtos.append({
            "id": row[0],
            "nome": row[1],
            "descricao": row[2],
            "marca": row[3],
            "preco": row[4],
            "imagem": row[5],
            "total_vendido": row[6]
        })

    cursor.close()
    con.close()

    return jsonify({
        "mensagem": "Top 3 produtos mais vendidos encontrados!",
        "produtos": produtos
    }), 200
# ============================================================
# 💸 ROTAS DE VENDAS, CARRINHO E CASHBACK
# ============================================================
@app.route('/vendas', methods=['GET'])
def listar_vendas():
    con = get_db_connection()
    cursor = con.cursor()

    cursor.execute("""
        SELECT 
            V.ID_VENDA,
            V.ID_PRODUTO,
            V.ID_CLIENTE,
            C.NOME AS NOME_CLIENTE,
            C.EMAIL AS EMAIL_CLIENTE,
            V.ID_VENDEDOR,
            VEND.NOME AS NOME_VENDEDOR,
            V.QUANTIDADE,
            V.VALOR_TOTAL
        FROM VENDAS V
        JOIN CADASTRO C ON V.ID_CLIENTE = C.ID_CADASTRO
        JOIN CADASTRO VEND ON V.ID_VENDEDOR = VEND.ID_CADASTRO
        ORDER BY V.ID_VENDA DESC
    """)

    vendas = cursor.fetchall()

    cursor.close()
    con.close()

    resultado = []
    for v in vendas:
        resultado.append({
            "id_venda": v[0],
            "id_produto": v[1],
            "id_cliente": v[2],
            "nome_cliente": v[3],
            "email_cliente": v[4],
            "id_vendedor": v[5],
            "nome_vendedor": v[6],
            "quantidade": v[7],
            "valor_total": float(v[8])
        })

    return jsonify(resultado), 200
@app.route('/venda', methods=['POST'])
def registrar_venda():
    data = request.get_json()

    id_cliente = data.get('id_cliente')
    id_vendedor = data.get('id_vendedor')
    id_produto = data.get('id_produto')
    quantidade = int(data.get('quantidade', 1))
    valor_unitario = float(data.get('valor_unitario', 0))

    if not data or not all([id_cliente, id_produto, valor_unitario]):
        return jsonify({"erro": "Campos obrigatórios ausentes"}), 400

    con = get_db_connection()
    cursor = con.cursor()

    try:
        # 🔹 Verificar se o cliente existe e é CLIENTE
        cursor.execute("SELECT CARGO FROM CADASTRO WHERE ID_CADASTRO = ?", (id_cliente,))
        row_cliente = cursor.fetchone()

        if not row_cliente:
            return jsonify({"erro": "Cliente não encontrado"}), 404

        if row_cliente[0].strip().lower() != "cliente":
            return jsonify({"erro": "O ID informado não pertence a um CLIENTE"}), 400

        # 🔹 Calcular valores
        valor_total = round(valor_unitario * quantidade, 2)
        valor_cashback = round(valor_total * 0.05, 2)

        # 🔹 Registrar venda
        cursor.execute("""
            INSERT INTO VENDAS (ID_PRODUTO, ID_CLIENTE, ID_VENDEDOR, QUANTIDADE, VALOR_TOTAL)
            VALUES (?, ?, ?, ?, ?)
            RETURNING ID_VENDA
        """, (id_produto, id_cliente, id_vendedor, quantidade, valor_total))

        id_venda = cursor.fetchone()[0]

        # 🔹 Registrar cashback agora com ID_VENDEDOR correto
        cursor.execute("""
            INSERT INTO CASHBACKS (ID_VENDA, VALOR_CASHBACK, ID_VENDEDOR, ID_CLIENTE)
            VALUES (?, ?, ?, ?)
            RETURNING ID_CASHBACK
        """, (id_venda, valor_cashback, id_vendedor, id_cliente,))

        id_cashback = cursor.fetchone()[0]

        con.commit()

        return jsonify({
            "mensagem": "Venda registrada com sucesso!",
            "id_venda": id_venda,
            "valor_total": valor_total,
            "cashback": {
                "id_cashback": id_cashback,
                "valor_cashback": valor_cashback
            }
        }), 201

    except Exception as e:
        con.rollback()
        return jsonify({"erro": str(e)}), 500

    finally:
        cursor.close()
        con.close()
@app.route('/cashbacks', methods=['GET'])
def listar_cashbacks():
    """
    📈 GET /cashbacks
    Lista cashbacks indicando o VENDEDOR ao invés do cliente.
    """
    con = get_db_connection()
    cursor = con.cursor()

    cursor.execute("""
        SELECT 
            C.ID_CASHBACK,
            V.ID_VENDEDOR,
            CAD.NOME AS NOME_VENDEDOR,
            C.ID_VENDA,
            C.VALOR_CASHBACK,
            C.DATA_GERACAO
        FROM CASHBACKS C
        JOIN VENDAS V 
            ON C.ID_VENDA = V.ID_VENDA
        JOIN CADASTRO CAD
            ON V.ID_VENDEDOR = CAD.ID_CADASTRO
        ORDER BY C.ID_CASHBACK DESC
    """)

    linhas = cursor.fetchall()
    cursor.close()
    con.close()

    resultado = []
    for c in linhas:
        resultado.append({
            "id_cashback": c[0],
            "id_vendedor": c[1],
            "nome_vendedor": c[2],
            "id_venda": c[3],
            "valor_cashback": float(c[4]),
            "data_geracao": str(c[5])
        })

    return jsonify(resultado), 200
@app.route('/cashback/total/<int:id_vendedor>', methods=['GET'])
def cashback_total(id_vendedor):
    con = get_db_connection()
    cursor = con.cursor()

    try:
        cursor.execute("""
            SELECT 
                COALESCE(
                    CAST(SUM(C.VALOR_CASHBACK) AS DOUBLE PRECISION),
                    0
                ) AS TOTAL
            FROM CASHBACKS C
            JOIN VENDAS V ON C.ID_VENDA = V.ID_VENDA
            WHERE V.ID_VENDEDOR = ?
        """, (id_vendedor,))

        row = cursor.fetchone()

        total = float(row[0])

        return jsonify({"total_cashback": total}), 200

    except Exception as e:
        return jsonify({"erro": str(e)}), 500

    finally:
        cursor.close()
        con.close()
@app.route('/carrinho/adicionar', methods=['POST'])
def adicionar_ao_carrinho():
    """
    🛍️ POST /carrinho/adicionar
    Adiciona um produto ao carrinho de um cliente ou vendedor, exceto admin.

    JSON esperado:
    {
        "email_cliente": "cliente@teste.com",
        "id_produto": 1,
        "quantidade": 2
    }
    """
    data = request.get_json()
    email_cliente = data.get('email_cliente')
    id_produto = data.get('id_produto')
    quantidade = int(data.get('quantidade', 1))

    if not all([email_cliente, id_produto, quantidade]):
        return jsonify({"erro": "Campos obrigatórios ausentes"}), 400

    con = get_db_connection()
    cursor = con.cursor()

    try:
        # 🔎 Verifica se o usuário existe
        cursor.execute("SELECT ID_CADASTRO, CARGO FROM CADASTRO WHERE EMAIL = ?", (email_cliente,))
        row_cliente = cursor.fetchone()

        if not row_cliente:
            return jsonify({"erro": "Usuário não encontrado"}), 404

        id_cliente = row_cliente[0]
        cargo = row_cliente[1].strip().lower()

        # ⛔ Admin NÃO pode ter carrinho
        if cargo == "admin":
            return jsonify({"erro": "Administradores não podem ter carrinho"}), 400

        # 🔎 Busca o produto
        cursor.execute("SELECT PRECO FROM PRODUTOS WHERE ID = ?", (id_produto,))
        row_produto = cursor.fetchone()

        if not row_produto:
            return jsonify({"erro": "Produto não encontrado"}), 404

        preco_unitario = float(row_produto[0])
        valor_total = round(preco_unitario * quantidade, 2)

        # 🔎 Verifica se o produto já está no carrinho
        cursor.execute("""
            SELECT ID_ITEM, QUANTIDADE, VALOR_TOTAL
            FROM CARRINHO
            WHERE ID_CLIENTE = ? AND ID_PRODUTO = ?
        """, (id_cliente, id_produto))
        existente = cursor.fetchone()

        if existente:
            # Atualiza item existente
            nova_qtd = existente[1] + quantidade
            novo_total = round(preco_unitario * nova_qtd, 2)

            cursor.execute("""
                UPDATE CARRINHO SET QUANTIDADE = ?, VALOR_TOTAL = ?
                WHERE ID_ITEM = ?
            """, (nova_qtd, novo_total, existente[0]))
        else:
            # Insere novo item
            cursor.execute("""
                INSERT INTO CARRINHO (ID_CLIENTE, ID_PRODUTO, QUANTIDADE, VALOR_UNITARIO, VALOR_TOTAL)
                VALUES (?, ?, ?, ?, ?)
            """, (id_cliente, id_produto, quantidade, preco_unitario, valor_total))

        con.commit()
        return jsonify({"mensagem": "Produto adicionado ao carrinho com sucesso!"}), 201

    except Exception as e:
        con.rollback()
        return jsonify({"erro": str(e)}), 500

    finally:
        cursor.close()
        con.close()
@app.route('/carrinho/<email_cliente>', methods=['GET'])
def listar_carrinho(email_cliente):
    """
    GET /carrinho/<email_cliente>
    Lista todos os produtos no carrinho de um cliente, com o caminho da imagem corrigido.
    """
    con = get_db_connection()
    cursor = con.cursor()

    try:
        # Verifica se o cliente existe
        cursor.execute("SELECT ID_CADASTRO FROM CADASTRO WHERE EMAIL = ?", (email_cliente,))
        row_cliente = cursor.fetchone()

        if not row_cliente:
            return jsonify({"erro": "Cliente não encontrado"}), 404

        id_cliente = row_cliente[0]

        # Busca os itens do carrinho
        cursor.execute("""
            SELECT C.ID_ITEM, P.NOME, P.MARCA, C.QUANTIDADE,
                   C.VALOR_UNITARIO, C.VALOR_TOTAL, C.DATA_ADICAO,
                   P.IMAGEM
            FROM CARRINHO C
            JOIN PRODUTOS P ON C.ID_PRODUTO = P.ID
            WHERE C.ID_CLIENTE = ?
            ORDER BY C.DATA_ADICAO DESC
        """, (id_cliente,))

        itens = cursor.fetchall()
        resultado = []

        for i in itens:
            imagem_completa = i[7] # Ex: "produto/104.png"

            # ⚠️ ALTERAÇÃO: Removemos a linha que pegava SÓ o nome do arquivo.
            # O campo P.IMAGEM do banco JÁ DEVE conter "produto/104.png"
            # (conforme a lógica do seu POST/PUT de produtos).

            resultado.append({
                "id_item": i[0],
                "nome_produto": i[1],
                "marca": i[2],
                "quantidade": i[3],
                "valor_unitario": float(i[4]),
                "valor_total": float(i[5]),
                "data_adicao": str(i[6]),
                "imagem_produto": imagem_completa # Retorna o caminho completo "produto/104.png"
            })

        return jsonify({
            "cliente": email_cliente,
            "total_itens": len(resultado),
            "carrinho": resultado
        })

    except Exception as e:
        return jsonify({"erro": str(e)}), 500

    finally:
        cursor.close()
        con.close()
@app.route('/carrinho/atualizar/<int:id_item>', methods=['PUT'])
def atualizar_quantidade_carrinho(id_item):
    """
    🔄 PUT /carrinho/atualizar/<id_item>
    Atualiza a quantidade de um item específico no carrinho.

    JSON esperado:
    {
        "quantidade": 5
    }
    """
    data = request.get_json()
    nova_quantidade = data.get("quantidade")

    if nova_quantidade is None or not isinstance(nova_quantidade, int) or nova_quantidade <= 0:
        return jsonify({"erro": "Quantidade inválida"}), 400

    con = get_db_connection()
    cursor = con.cursor()

    try:
        # 1. Busca o item para obter ID_PRODUTO, ID_CLIENTE e VALOR_UNITARIO
        cursor.execute("SELECT ID_PRODUTO, ID_CLIENTE, VALOR_UNITARIO FROM CARRINHO WHERE ID_ITEM = ?", (id_item,))
        item = cursor.fetchone()

        if not item:
            return jsonify({"erro": "Item não encontrado no carrinho"}), 404

        id_produto, id_cliente, valor_unitario = item

        # ⚠️ Garante que o valor unitário é float para cálculo
        valor_unitario = float(valor_unitario)

        # 2. Calcula o novo valor total
        novo_valor_total = nova_quantidade * valor_unitario

        # 3. Atualiza a quantidade e o valor total no banco
        cursor.execute("""
            UPDATE CARRINHO
            SET QUANTIDADE = ?,
                VALOR_TOTAL = ?
            WHERE ID_ITEM = ?
        """, (nova_quantidade, novo_valor_total, id_item))

        con.commit()

        return jsonify({
            "mensagem": "Quantidade atualizada com sucesso!",
            "id_item": id_item,
            "nova_quantidade": nova_quantidade,
            "novo_valor_total": novo_valor_total
        }), 200

    except Exception as e:
        con.rollback()
        return jsonify({"erro": str(e)}), 500
    finally:
        cursor.close()
        con.close()
@app.route('/carrinho/remover/<int:id_item>', methods=['DELETE'])
def remover_item_carrinho(id_item):
    """
    🗑 DELETE /carrinho/remover/<id_item>
    Remove um item do carrinho.

    Parâmetro:
    - id_item: ID do item a ser removido do carrinho.
    """
    con = get_db_connection()  # Conecta ao banco de dados
    cursor = con.cursor()

    try:
        # Verifica se o item existe no carrinho
        cursor.execute("SELECT ID_ITEM FROM CARRINHO WHERE ID_ITEM = ?", (id_item,))
        if not cursor.fetchone():
            return jsonify({"erro": "Item não encontrado"}), 404  # Retorna erro caso o item não exista

        # Deleta o item do carrinho
        cursor.execute("DELETE FROM CARRINHO WHERE ID_ITEM = ?", (id_item,))
        con.commit()  # Confirma a exclusão no banco
        return jsonify({"mensagem": "Item removido do carrinho com sucesso!"}), 200  # Retorna sucesso

    except Exception as e:
        con.rollback()  # Caso ocorra erro, faz rollback da transação
        return jsonify({"erro": str(e)}), 500  # Retorna erro caso algo dê errado
    finally:
        cursor.close()  # Fecha o cursor do banco
        con.close()  # Fecha a conexão com o banco
@app.route('/carrinho/finalizar', methods=['POST'])
def finalizar_compra_carrinho():
    data = request.get_json()
    email_cliente = data.get("email_cliente")

    if not email_cliente:
        return jsonify({"erro": "E-mail do cliente é obrigatório"}), 400

    con = get_db_connection()
    cursor = con.cursor()

    try:
        # Buscar cliente
        cursor.execute("SELECT ID_CADASTRO, CARGO FROM CADASTRO WHERE EMAIL = ?", (email_cliente,))
        row_cliente = cursor.fetchone()

        if not row_cliente:
            return jsonify({"erro": "Cliente não encontrado"}), 404

        if row_cliente[1].strip().lower() != "cliente":
            return jsonify({"erro": "Somente clientes podem finalizar compras"}), 400

        id_cliente = row_cliente[0]

        # Buscar itens do carrinho
        cursor.execute("""
            SELECT ID_ITEM, ID_PRODUTO, QUANTIDADE, VALOR_UNITARIO, VALOR_TOTAL
            FROM CARRINHO
            WHERE ID_CLIENTE = ?
        """, (id_cliente,))

        itens = cursor.fetchall()

        if not itens:
            return jsonify({"erro": "Carrinho está vazio"}), 400

        vendas_realizadas = []

        # Processar todos os itens
        for item in itens:
            _, id_produto, quantidade, valor_unitario, valor_total = item

            valor_unitario = float(valor_unitario)
            valor_total = float(valor_total)

            # BUSCAR O VENDEDOR DO PRODUTO (CORRIGIDO)
            cursor.execute("SELECT ID_VENDEDOR FROM PRODUTOS WHERE ID_PRODUTO = ?", (id_produto,))
            row_vendedor = cursor.fetchone()

            if not row_vendedor or row_vendedor[0] is None:
                return jsonify({"erro": f"Produto {id_produto} sem vendedor associado"}), 400

            id_vendedor = row_vendedor[0]

            # Registrar venda
            cursor.execute("""
                INSERT INTO VENDAS (ID_PRODUTO, ID_CLIENTE, ID_VENDEDOR, QUANTIDADE, VALOR_TOTAL)
                VALUES (?, ?, ?, ?, ?)
                RETURNING ID_VENDA
            """, (id_produto, id_cliente, id_vendedor, quantidade, valor_total))

            id_venda = cursor.fetchone()[0]

            # Cashback
            valor_cashback = round(valor_total * 0.05, 2)

            # Inserir cashback COM VENDEDOR (CORRIGIDO)
            cursor.execute("""
                INSERT INTO CASHBACKS (ID_VENDA, VALOR_CASHBACK, ID_VENDEDOR)
                VALUES (?, ?, ?)
                RETURNING ID_CASHBACK
            """, (id_venda, valor_cashback, id_vendedor))

            id_cashback = cursor.fetchone()[0]

            vendas_realizadas.append({
                "id_venda": id_venda,
                "id_produto": id_produto,
                "id_vendedor": id_vendedor,
                "quantidade": quantidade,
                "valor_unitario": valor_unitario,
                "valor_total": valor_total,
                "cashback": {
                    "id_cashback": id_cashback,
                    "valor_cashback": valor_cashback
                }
            })

        # Limpar carrinho após finalizar
        cursor.execute("DELETE FROM CARRINHO WHERE ID_CLIENTE = ?", (id_cliente,))

        con.commit()

        return jsonify({
            "mensagem": "Compra finalizada com sucesso!",
            "cliente": email_cliente,
            "total_itens_comprados": len(vendas_realizadas),
            "vendas": vendas_realizadas
        }), 201

    except Exception as e:
        con.rollback()
        return jsonify({"erro": str(e)}), 500

    finally:
        cursor.close()
        con.close()
@app.route('/usuarios', methods=['GET'])
def listar_usuarios():
    con = get_db_connection()
    cursor = con.cursor()

    try:
        cursor.execute("SELECT ID_CADASTRO, NOME, EMAIL FROM CADASTRO WHERE CARGO = 'cliente'")
        usuarios = cursor.fetchall()

        lista = []
        for u in usuarios:
            lista.append({
                "id": u[0],
                "nome": u[1],
                "email": u[2]
            })

        return jsonify(lista), 200

    except Exception as e:
        return jsonify({"erro": str(e)}), 500

    finally:
        cursor.close()
        con.close()
@app.route('/marcas_mais_vendidas', methods=['GET'])
def marcas_mais_vendidas():
    """
    📊 GET /marcas_mais_vendidas
    Retorna uma lista das marcas mais vendidas.
    Retorna:
        - Lista de marcas e o número de vendas.
    """
    con = get_db_connection()
    cursor = con.cursor()

    # Consulta para contar as vendas por marca
    cursor.execute("""
        SELECT P.MARCA, COUNT(V.ID_VENDA) AS NUM_VENDAS
        FROM PRODUTOS P
        JOIN VENDAS V ON P.ID = V.ID_PRODUTO
        GROUP BY P.MARCA
        ORDER BY NUM_VENDAS DESC
    """)

    marcas = cursor.fetchall()  # Retorna todas as marcas e o número de vendas

    cursor.close()
    con.close()

    # Cria uma lista de dicionários com a marca e o número de vendas
    resultado = []
    for marca in marcas:
        resultado.append({
            "marca": marca[0],
            "numero_de_vendas": marca[1]
        })

    return jsonify({
        "mensagem": "Marcas mais vendidas",
        "marcas": resultado
    }), 200
@app.route('/vendas_por_mes', methods=['GET'])
def vendas_por_mes():
    """
    📅 GET /vendas_por_mes
    Retorna o total de vendas realizadas por mês no Firebird.
    """
    con = get_db_connection()
    cursor = con.cursor()

    # Consulta compatível com Firebird
    cursor.execute("""
        SELECT 
            EXTRACT(YEAR FROM CAST(DATA_VENDA AS DATE)) AS ANO,
            EXTRACT(MONTH FROM CAST(DATA_VENDA AS DATE)) AS MES,
            COUNT(ID_VENDA) AS TOTAL_VENDAS
        FROM VENDAS
        GROUP BY 
            EXTRACT(YEAR FROM CAST(DATA_VENDA AS DATE)),
            EXTRACT(MONTH FROM CAST(DATA_VENDA AS DATE))
        ORDER BY 
            EXTRACT(YEAR FROM CAST(DATA_VENDA AS DATE)),
            EXTRACT(MONTH FROM CAST(DATA_VENDA AS DATE))
    """)

    vendas = cursor.fetchall()
    cursor.close()
    con.close()

    # Monta JSON de resposta
    resultado = []
    for v in vendas:
        # Os índices dependem da ordem dos campos no SELECT
        ano = int(v[0])
        mes = int(v[1])
        total = int(v[2])
        resultado.append({
            "ano": ano,
            "mes": mes,
            "total_vendas": total
        })

    return jsonify({
        "mensagem": "Total de vendas por mês ",
        "vendas_por_mes": resultado
    }), 200
@app.route('/cashback_por_mes', methods=['GET'])
def cashback_por_mes():
    """
    💰 GET /cashback_por_mes
    Retorna o total de cashback gerado por mês no Firebird.
    Compatível com Firebird + FDB (evita erro SQLCODE -804).
    """
    con = get_db_connection()
    cursor = con.cursor()

    cursor.execute("""
        SELECT 
            EXTRACT(YEAR FROM DATA_GERACAO) AS ANO,
            EXTRACT(MONTH FROM DATA_GERACAO) AS MES,
            COALESCE(
                CAST(
                    SUM(COALESCE(VALOR_CASHBACK, 0)) 
                    AS DOUBLE PRECISION
                ),
                0
            ) AS TOTAL_CASHBACK
        FROM CASHBACKS
        GROUP BY 
            EXTRACT(YEAR FROM DATA_GERACAO),
            EXTRACT(MONTH FROM DATA_GERACAO)
        ORDER BY 
            EXTRACT(YEAR FROM DATA_GERACAO),
            EXTRACT(MONTH FROM DATA_GERACAO)
    """)

    linhas = cursor.fetchall()
    cursor.close()
    con.close()

    resultado = []
    for linha in linhas:
        ano = int(linha[0])
        mes = int(linha[1])
        total_cashback = float(linha[2])

        resultado.append({
            "ano": ano,
            "mes": mes,
            "total_cashback": total_cashback
        })

    return jsonify({
        "mensagem": "Total de cashback por mês",
        "cashback_por_mes": resultado
    }), 200
@app.route('/vendedores/populares', methods=['GET'])
def vendedores_populares():
    """
    🔥 Retorna os 5 vendedores com mais vendas
    """
    con = get_db_connection()
    cursor = con.cursor()

    query = """
        SELECT 
            C.ID_CADASTRO AS ID_VENDEDOR,
            C.NOME AS NOME_VENDEDOR,
            COUNT(V.ID_VENDA) AS TOTAL_VENDAS
        FROM VENDAS V
        INNER JOIN CADASTRO C ON V.ID_VENDEDOR = C.ID_CADASTRO
        GROUP BY C.ID_CADASTRO, C.NOME
        ORDER BY TOTAL_VENDAS DESC
        ROWS 1 TO 5
    """

    cursor.execute(query)
    linhas = cursor.fetchall()

    resultado = []
    for row in linhas:
        resultado.append({
            'id_vendedor': row[0],
            'nome': row[1],
            'total_vendas': row[2]
        })

    cursor.close()
    con.close()

    return jsonify({'vendedores_populares': resultado}), 200
# ============================================================
# 🚀 PDF
# ============================================================
# ---------- CLIENTES ----------
@app.route('/pdf/clientes', methods=['GET'])
def pdf_clientes():
    try:
        # Conecta no banco de dados
        con = get_db_connection()
        cur = con.cursor()
        # Executa a consulta para buscar clientes ativos ou inativos ordenados por nome
        cur.execute("""
            SELECT ID_CADASTRO, NOME, EMAIL, ATIVO
            FROM CADASTRO
            WHERE UPPER(CARGO) = 'CLIENTE'
            ORDER BY NOME
        """)
        usuarios = cur.fetchall()  # Busca todos os resultados da consulta
        cur.close()  # Fecha cursor
        con.close()  # Fecha conexão

        pdf = FPDF()  # Cria objeto PDF
        pdf.add_page()  # Adiciona uma página

        # Define fonte para o título e escreve o título centralizado
        pdf.set_font("Helvetica", "B", 18)
        pdf.cell(0, 10, "Relatório de Clientes", ln=True, align="C")
        pdf.ln(8)  # Adiciona espaço vertical

        # Cabeçalho da tabela com fundo escuro e texto branco
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_fill_color(40, 40, 40)
        pdf.set_text_color(255, 255, 255)
        pdf.set_draw_color(70, 70, 70)
        pdf.cell(20, 10, "ID", 1, 0, "C", True)
        pdf.cell(60, 10, "NOME", 1, 0, "C", True)
        pdf.cell(70, 10, "EMAIL", 1, 0, "C", True)
        pdf.cell(30, 10, "STATUS", 1, 1, "C", True)

        # Corpo da tabela com dados dos usuários
        pdf.set_font("Helvetica", "B", 11)
        fill = False  # Controle para alternar cor de fundo das linhas
        for u in usuarios:
            # Alterna cor de fundo entre azul claro e branco
            pdf.set_fill_color(197, 220, 255) if fill else pdf.set_fill_color(255, 255, 255)
            pdf.set_draw_color(60, 60, 60)  # Cor da borda da célula
            pdf.set_text_color(0, 0, 0)  # Cor do texto padrão (preto)
            # Preenchimento das células com dados
            pdf.cell(20, 10, str(u[0]), 1, 0, "C", fill)  # ID
            pdf.cell(60, 10, str(u[1]), 1, 0, "L", fill)  # Nome
            pdf.cell(70, 10, str(u[2]), 1, 0, "L", fill)  # Email

            # Define a cor e texto do status de acordo com o campo ATIVO
            if u[3] == 1:
                pdf.set_text_color(0, 180, 0)  # Verde para ativo
                status = "ATIVO"
            else:
                pdf.set_text_color(200, 0, 0)  # Vermelho para inativo
                status = "INATIVO"
            pdf.cell(30, 10, status, 1, 1, "C", fill)  # Status da conta
            fill = not fill  # Alterna a cor da linha

        # Linha em branco e informações finais do relatório
        pdf.ln(5)
        pdf.set_text_color(0, 0, 0)
        pdf.set_font("Helvetica", "B", 12)
        # Total de registros no relatório
        pdf.cell(0, 10, f"Total de registros: {len(usuarios)}", ln=True)
        # Data e hora de geração do relatório
        pdf.cell(0, 10, f"Gerado em {datetime.datetime.now().strftime('%d/%m/%Y %H:%M:%S')}", ln=True)

        # Define o caminho para salvar o arquivo PDF
        caminho_pdf = os.path.join(os.getcwd(), "static", "relatorio_clientes.pdf")
        pdf.output(caminho_pdf)  # Salva o arquivo PDF no caminho definido

        # Envia o arquivo como anexo para download
        return send_file(caminho_pdf, as_attachment=True)

    except Exception as e:  # Em caso de erro, retorna um JSON com a mensagem
        return jsonify({"erro": str(e)}), 500
# ---------- VENDEDORES ----------
@app.route('/pdf/vendedores', methods=['GET'])
def pdf_vendedores():
    try:
        # Conecta ao banco de dados
        con = get_db_connection()
        cur = con.cursor()
        # Consulta os vendedores cadastrados
        cur.execute("""
            SELECT ID_CADASTRO, NOME, EMAIL, ATIVO
            FROM CADASTRO
            WHERE UPPER(CARGO) = 'VENDEDOR'
            ORDER BY NOME
        """)
        usuarios = cur.fetchall()
        cur.close()
        con.close()

        pdf = FPDF()
        pdf.add_page()

        # Título do relatório de vendedores
        pdf.set_font("Helvetica", "B", 18)
        pdf.cell(0, 10, "Relatório de Vendedores", ln=True, align="C")
        pdf.ln(8)

        # Cabeçalho da tabela dos vendedores
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_fill_color(40, 40, 40)
        pdf.set_text_color(255, 255, 255)
        pdf.set_draw_color(70, 70, 70)
        pdf.cell(20, 10, "ID", 1, 0, "C", True)
        pdf.cell(60, 10, "NOME", 1, 0, "C", True)
        pdf.cell(70, 10, "EMAIL", 1, 0, "C", True)
        pdf.cell(30, 10, "STATUS", 1, 1, "C", True)

        # Dados dos vendedores na tabela
        pdf.set_font("Helvetica", "B", 11)
        fill = False
        for u in usuarios:
            # Alterna cores das linhas da tabela
            pdf.set_fill_color(197, 220, 255) if fill else pdf.set_fill_color(255, 255, 255)
            pdf.set_draw_color(60, 60, 60)
            pdf.set_text_color(0, 0, 0)
            # Dados ID, Nome e Email
            pdf.cell(20, 10, str(u[0]), 1, 0, "C", fill)
            pdf.cell(60, 10, str(u[1]), 1, 0, "L", fill)
            pdf.cell(70, 10, str(u[2]), 1, 0, "L", fill)

            # Define status ativo/inativo com cores
            if u[3] == 1:
                pdf.set_text_color(0, 180, 0)
                status = "ATIVO"
            else:
                pdf.set_text_color(200, 0, 0)
                status = "INATIVO"
            pdf.cell(30, 10, status, 1, 1, "C", fill)
            fill = not fill

        # Dados finais e data de geração
        pdf.ln(5)
        pdf.set_text_color(0, 0, 0)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 10, f"Total de registros: {len(usuarios)}", ln=True)
        pdf.cell(0, 10, f"Gerado em {datetime.datetime.now().strftime('%d/%m/%Y %H:%M:%S')}", ln=True)

        # Salva e envia o PDF dos vendedores
        caminho_pdf = os.path.join(os.getcwd(), "static", "relatorio_vendedor.pdf")
        pdf.output(caminho_pdf)

        return send_file(caminho_pdf, as_attachment=True)

    except Exception as e:
        return jsonify({"erro": str(e)}), 500
# ---------- ADMINISTRADORES ----------
@app.route('/pdf/adms', methods=['GET'])
def pdf_adms():
    try:
        # Conexão com o banco para buscar administradores
        con = get_db_connection()
        cur = con.cursor()
        cur.execute("""
            SELECT ID_CADASTRO, NOME, EMAIL, ATIVO
            FROM CADASTRO
            WHERE UPPER(CARGO) = 'ADM'
            ORDER BY NOME
        """)
        usuarios = cur.fetchall()
        cur.close()
        con.close()

        pdf = FPDF()
        pdf.add_page()

        # Título do relatório de administradores
        pdf.set_font("Helvetica", "B", 18)
        pdf.cell(0, 10, "Relatório de Administradores", ln=True, align="C")
        pdf.ln(8)

        # Cabeçalho da tabela dos administradores
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_fill_color(40, 40, 40)
        pdf.set_text_color(255, 255, 255)
        pdf.set_draw_color(70, 70, 70)
        pdf.cell(20, 10, "ID", 1, 0, "C", True)
        pdf.cell(60, 10, "NOME", 1, 0, "C", True)
        pdf.cell(70, 10, "EMAIL", 1, 0, "C", True)
        pdf.cell(30, 10, "STATUS", 1, 1, "C", True)

        # Linhas da tabela contendo dados
        pdf.set_font("Helvetica", "B", 11)
        fill = False
        for u in usuarios:
            pdf.set_fill_color(197, 220, 255) if fill else pdf.set_fill_color(255, 255, 255)
            pdf.set_draw_color(60, 60, 60)
            pdf.set_text_color(0, 0, 0)
            # Detalhes ID, Nome e Email
            pdf.cell(20, 10, str(u[0]), 1, 0, "C", fill)
            pdf.cell(60, 10, str(u[1]), 1, 0, "L", fill)
            pdf.cell(70, 10, str(u[2]), 1, 0, "L", fill)

            # Status ativo ou inativo em cores distintas
            if u[3] == 1:
                pdf.set_text_color(0, 180, 0)
                status = "ATIVO"
            else:
                pdf.set_text_color(200, 0, 0)
                status = "INATIVO"
            pdf.cell(30, 10, status, 1, 1, "C", fill)
            fill = not fill

        # Informação do total de registros e data de geração do arquivo
        pdf.ln(5)
        pdf.set_text_color(0, 0, 0)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 10, f"Total de registros: {len(usuarios)}", ln=True)
        pdf.cell(0, 10, f"Gerado em {datetime.datetime.now().strftime('%d/%m/%Y %H:%M:%S')}", ln=True)

        # Caminho do arquivo PDF a ser salvo e enviado
        caminho_pdf = os.path.join(os.getcwd(), "static", "relatorio_adms.pdf")
        pdf.output(caminho_pdf)

        # Envia arquivo para download
        return send_file(caminho_pdf, as_attachment=True)

    except Exception as e:
        # Retorna erro em formato JSON caso tenha problema ao gerar relatório
        return jsonify({"erro": str(e)}), 500
# ============================================================
# 🚀 EXECUÇÃO DO SERVIDOR
# ============================================================
if __name__ == '__main__':
    # Inicia servidor Flask na porta 5000 e permite debug para desenvolvimento
    app.run(host='0.0.0.0', port=5000, debug=True)