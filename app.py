import os
import time
import sqlite3
from flask import Flask, render_template_string, request, redirect, url_for, session
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'super_secret_school_key_v7'

UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def get_db_connection():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nickname TEXT NOT NULL,
            filename TEXT NOT NULL,
            timestamp REAL
        )
    ''')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS upload_timers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nickname TEXT NOT NULL,
            upload_time REAL NOT NULL
        )
    ''')
    conn.commit()
    conn.close()

init_db()

def format_time(timestamp):
    if not timestamp:
        return ""
    return time.strftime('%H:%M', time.localtime(timestamp))

# --- ШАБЛОН ВХОДА ---
LOGIN_TEMPLATE = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Вход — 32 смешные фотки с школы</title>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <style>
        body { font-family: 'Inter', sans-serif; background: #f2f2f7; height: 100vh; display: flex; justify-content: center; align-items: center; margin: 0; }
        .login-box { background: white; padding: 35px 30px; border-radius: 24px; box-shadow: 0 10px 30px rgba(0,0,0,0.05); width: 100%; max-width: 340px; text-align: center; }
        h1 { font-size: 1.5rem; color: #000; margin-bottom: 8px; font-weight: 700; letter-spacing: -0.5px; }
        p { color: #8e8e93; font-size: 0.9rem; margin-bottom: 24px; }
        input[type="text"] { width: 100%; padding: 14px 16px; border: 1px solid #e5e5ea; border-radius: 14px; font-size: 1rem; margin-bottom: 16px; box-sizing: border-box; outline: none; background: #f2f2f7; font-family: inherit; }
        input[type="text"]:focus { border-color: #007aff; background: white; }
        button { width: 100%; padding: 14px; background: #007aff; color: white; border: none; border-radius: 14px; font-size: 1rem; font-weight: 600; cursor: pointer; font-family: inherit; transition: background 0.2s; }
        button:hover { background: #0056b3; }
    </style>
</head>
<body>
    <div class="login-box">
        <h1>32 смешные фотки</h1>
        <p>Введи ник, чтобы войти в чат</p>
        <form action="/login" method="post">
            <input type="text" name="nickname" placeholder="Твой никнейм" required autocomplete="off">
            <button type="submit">Войти</button>
        </form>
    </div>
</body>
</html>
"""

# --- СУПЕР КРАСИВЫЙ ИНТЕРФЕЙС БЕЗ ПУСТОТЫ ---
MAIN_TEMPLATE = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>32 смешные фотки с школы</title>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: 'Inter', sans-serif; background: #f2f2f7; color: #000000; padding-bottom: 90px; display: flex; flex-direction: column; align-items: center; }
        
        header { position: fixed; top: 0; left: 0; right: 0; height: 60px; background: rgba(255, 255, 255, 0.85); backdrop-filter: blur(20px); -webkit-backdrop-filter: blur(20px); border-bottom: 1px solid rgba(0,0,0,0.05); display: flex; align-items: center; justify-content: center; z-index: 100; }
        header h1 { font-size: 1.1rem; font-weight: 700; letter-spacing: -0.3px; color: #000; }

        .container { width: 100%; max-width: 500px; margin-top: 75px; padding: 0 12px; }

        .error-msg { background: #ff3b30; color: white; padding: 12px; border-radius: 14px; margin-bottom: 15px; font-weight: 500; text-align: center; font-size: 0.9rem; animation: shake 0.3s; }

        /* Красивое заполнение пустого места (Заглушка, если нет постов) */
        .empty-welcome { background: white; border-radius: 24px; padding: 30px 20px; text-align: center; box-shadow: 0 4px 15px rgba(0,0,0,0.03); border: 1px solid rgba(0,0,0,0.02); margin-top: 20px; }
        .empty-icon { font-size: 3.5rem; margin-bottom: 15px; display: inline-block; animation: bounce 2s infinite; }
        .empty-welcome h2 { font-size: 1.3rem; font-weight: 700; margin-bottom: 10px; color: #000; }
        .empty-welcome p { font-size: 0.9rem; color: #8e8e93; line-height: 1.4; margin-bottom: 20px; }
        .instruction-card { background: #f2f2f7; border-radius: 16px; padding: 15px; text-align: left; margin-bottom: 20px; }
        .instruction-card h3 { font-size: 0.85rem; text-transform: uppercase; color: #8e8e93; margin-bottom: 8px; font-weight: 700; letter-spacing: 0.5px; }
        .instruction-card ul { list-style: none; }
        .instruction-card li { font-size: 0.9rem; color: #3a3a3c; margin-bottom: 6px; display: flex; align-items: center; gap: 8px; }
        .btn-start-chat { background: #007aff; color: white; border: none; padding: 12px 24px; border-radius: 12px; font-size: 0.95rem; font-weight: 600; cursor: pointer; display: inline-flex; align-items: center; gap: 8px; }

        /* Лента диалога */
        .feed { display: flex; flex-direction: column; gap: 14px; width: 100%; }
        .message-wrapper { display: flex; width: 100%; align-items: flex-end; gap: 8px; }
        
        /* Мои сообщения (Справа) */
        .my-post-wrapper { justify-content: flex-end; }
        .my-post-wrapper .post {
            background: linear-gradient(135deg, #007aff 0%, #0056b3 100%);
            color: white;
            border-radius: 20px 20px 4px 20px;
        }
        .my-post-wrapper .post-author { color: rgba(255, 255, 255, 0.9); }
        .my-post-wrapper .post-time { color: rgba(255, 255, 255, 0.65); }

        /* Чужие сообщения (Слева) */
        .other-post-wrapper { justify-content: flex-start; }
        .other-post-wrapper .post {
            background: #ffffff;
            color: #000000;
            border-radius: 20px 20px 20px 4px;
            border: 1px solid rgba(0,0,0,0.03);
        }
        .other-post-wrapper .post-author { color: #007aff; }
        .other-post-wrapper .post-time { color: #8e8e93; }

        .post { overflow: hidden; box-shadow: 0 2px 8px rgba(0,0,0,0.04); max-width: 80%; display: flex; flex-direction: column; }
        .post-header { padding: 10px 14px 4px 14px; display: flex; justify-content: space-between; align-items: center; gap: 20px; }
        .post-author { font-weight: 600; font-size: 0.85rem; }
        .post-time { font-size: 0.75rem; }
        
        .post-img-wrapper { width: 100%; padding: 2px 10px 10px 10px; box-sizing: border-box; }
        .post-img { width: 100%; max-height: 450px; object-fit: contain; display: block; border-radius: 12px; }

        .avatar { width: 34px; height: 34px; background: #e5e5ea; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-weight: 700; font-size: 0.85rem; color: #555; text-transform: uppercase; border: 1px solid rgba(0,0,0,0.05); }

        /* Модалка загрузки */
        .modal { display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.4); backdrop-filter: blur(5px); z-index: 200; justify-content: center; align-items: center; }
        .modal-content { background: white; padding: 28px; border-radius: 24px; width: 90%; max-width: 360px; position: relative; box-shadow: 0 20px 40px rgba(0,0,0,0.15); }
        .modal-title { font-size: 1.1rem; font-weight: 700; margin-bottom: 20px; text-align: center; color: #000; }
        .close-modal { position: absolute; top: 18px; right: 20px; font-size: 1.4rem; cursor: pointer; color: #8e8e93; }

        .file-select { width: 100%; padding: 12px; border: 1px solid #e5e5ea; border-radius: 12px; margin-bottom: 20px; background: #f2f2f7; font-family: inherit; }
        .btn-send { width: 100%; padding: 14px; background: #007aff; color: white; border: none; border-radius: 14px; font-size: 1rem; font-weight: 600; cursor: pointer; font-family: inherit; }

        /* Нижний таб-бар */
        .bottom-nav { position: fixed; bottom: 0; left: 0; right: 0; height: 65px; background: rgba(255, 255, 255, 0.85); backdrop-filter: blur(20px); -webkit-backdrop-filter: blur(20px); border-top: 1px solid rgba(0,0,0,0.05); display: flex; justify-content: space-around; align-items: center; z-index: 100; }
        .nav-item { background: none; border: none; font-size: 0.8rem; color: #8e8e93; cursor: pointer; display: flex; flex-direction: column; align-items: center; font-family: inherit; font-weight: 600; text-decoration: none; gap: 2px; }
        .nav-item:hover { color: #007aff; }
        .nav-item-active { color: #000; }
        
        .btn-add-trigger { background: #007aff; color: white; width: 46px; height: 46px; border-radius: 50%; border: none; font-size: 1.8rem; display: flex; align-items: center; justify-content: center; cursor: pointer; transition: transform 0.2s, background 0.2s; box-shadow: 0 4px 14px rgba(0,122,255,0.4); margin-bottom: 10px; }
        .btn-add-trigger:hover { background: #0056b3; transform: scale(1.05); }

        @keyframes shake {
            0%, 100% { transform: translateX(0); }
            25% { transform: translateX(-5px); }
            75% { transform: translateX(5px); }
        }
        @keyframes bounce {
            0%, 100% { transform: translateY(0); }
            50% { transform: translateY(-8px); }
        }
    </style>
</head>
<body>

    <header>
        <h1>32 смешные фотки с школы</h1>
    </header>

    <div class="container">
        {% if error %}
            <div class="error-msg">{{ error }}</div>
        {% endif %}

        <div class="feed">
            {% if not posts %}
                <!-- НАПОЛНЕНИЕ ПУСТОГО МЕСТА: Блок приветствия и правил -->
                <div class="empty-welcome">
                    <span class="empty-icon">📸</span>
                    <h2>Добро пожаловать в Школьный Архив!</h2>
                    <p>Здесь пока нет ни одного сообщения. Стань первым, кто создаст историю нашего класса и выложит первый локальный мем!</p>
                    
                    <div class="instruction-card">
                        <h3>⚡️ Правила и возможности:</h3>
                        <ul>
                            <li>📌 Анонимность по выбранному никнейму</li>
                            <li>ограничение: не более 5 фото в час от одного человека</li>
                            <li>💬 Твои посты — синие, посты друзей — белые</li>
                        </ul>
                    </div>

                    <button class="btn-start-chat" onclick="openModal()">
                        <span>Закинуть первую фотку</span>
                        <span>➡️</span>
                    </button>
                </div>
            {% endif %}
            
            {% for post in posts %}
                {% set is_me = post['nickname'] == session['nickname'] %}
                <div class="message-wrapper {{ 'my-post-wrapper' if is_me else 'other-post-wrapper' }}">
                    {% if not is_me %}
                        <div class="avatar">{{ post['nickname'][0] }}</div>
                    {% endif %}
                    <div class="post">
                        <div class="post-header">
                            <span class="post-author">@{{ post['nickname'] }}</span>
                            <span class="post-time">{{ format_time(post['timestamp']) }}</span>
                        </div>
                        <div class="post-img-wrapper">
                            <img class="post-img" src="{{ url_for('static', filename='uploads/' + post['filename']) }}">
                        </div>
                    </div>
                </div>
            {% endfor %}
        </div>
    </div>

    <div class="bottom-nav">
        <div class="nav-item nav-item-active">
            <span style="font-size: 1.3rem;">👤</span>
            <span>@{{ session['nickname'] }}</span>
        </div>
        
        <button class="btn-add-trigger" onclick="openModal()">+</button>
        
        <a href="/logout" class="nav-item" style="color: #ff3b30;">
            <span style="font-size: 1.3rem;">🚪</span>
            <span>Выйти</span>
        </a>
    </div>

    <div class="modal" id="uploadModal">
        <div class="modal-content">
            <span class="close-modal" onclick="closeModal()">&times;</span>
            <div class="modal-title">Отправить в чат</div>
            <form action="/upload" method="post" enctype="multipart/form-data">
                <input type="file" name="photo" class="file-select" accept="image/*" required>
                <button type="submit" class="btn-send">Отправить фото</button>
            </form>
        </div>
    </div>

    <script>
        function openModal() { document.getElementById('uploadModal').style.display = 'flex'; }
        function closeModal() { document.getElementById('uploadModal').style.display = 'none'; }
        window.onclick = function(event) {
            let modal = document.getElementById('uploadModal');
            if (event.target == modal) { closeModal(); }
        }
    </script>

</body>
</html>
"""

@app.route('/')
def index():
    if 'nickname' not in session:
        return render_template_string(LOGIN_TEMPLATE)
    
    conn = get_db_connection()
    posts = conn.execute('SELECT * FROM posts ORDER BY id ASC').fetchall()
    conn.close()
    
    error = request.args.get('error')
    return render_template_string(MAIN_TEMPLATE, posts=posts, error=error, format_time=format_time)

@app.route('/login', methods=['POST'])
def login():
    nickname = request.form.get('nickname').strip()
    if nickname:
        session['nickname'] = nickname
    return redirect(url_for('index'))

@app.route('/logout')
def logout():
    session.pop('nickname', None)
    return redirect(url_for('index'))

@app.route('/upload', methods=['POST'])
def upload():
    if 'nickname' not in session:
        return redirect(url_for('index'))
    
    nickname = session['nickname']
    file = request.files.get('photo')
    
    if file:
        current_time = time.time()
        conn = get_db_connection()
        
        conn.execute('DELETE FROM upload_timers WHERE nickname = ? AND ? - upload_time > 3600', (nickname, current_time))
        upload_count = conn.execute('SELECT COUNT(*) FROM upload_timers WHERE nickname = ?', (nickname,)).fetchone()[0]
        
        if upload_count >= 5:
            conn.close()
            return redirect(url_for('index', error="Лимит! Не больше 5 фото в час."))
        
        filename = f"{int(current_time)}_{secure_filename(file.filename)}"
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        
        conn.execute('INSERT INTO posts (nickname, filename, timestamp) VALUES (?, ?, ?)', (nickname, filename, current_time))
        conn.execute('INSERT INTO upload_timers (nickname, upload_time) VALUES (?, ?)', (nickname, current_time))
        
        conn.commit()
        conn.close()
        
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)