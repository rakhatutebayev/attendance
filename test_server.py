#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Простой тест для проверки работы Flask сервера
"""

from flask import Flask

app = Flask(__name__)

@app.route('/')
def hello():
    return '''
    <html>
    <head><title>Тест сервера</title></head>
    <body>
        <h1>✓ Сервер работает!</h1>
        <p>Если вы видите это сообщение, значит Flask работает правильно.</p>
        <p>Теперь можно запустить основное приложение: <code>python app.py</code></p>
    </body>
    </html>
    '''

@app.route('/test')
def test():
    return {'status': 'ok', 'message': 'Сервер работает'}

if __name__ == '__main__':
    print("Тестовый сервер запускается на http://127.0.0.1:5000")
    print("Откройте в браузере для проверки")
    app.run(host='127.0.0.1', port=5000, debug=False)
