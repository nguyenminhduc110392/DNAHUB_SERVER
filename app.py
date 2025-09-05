from flask import Flask, jsonify
from license_bp import license_bp
import os

app = Flask(__name__, template_folder='templates', static_folder='static')

# Secret key để dùng flash messages
app.secret_key = 'dev_secret_key'

# Đăng ký Blueprint
app.register_blueprint(license_bp)

# Đảm bảo file tồn tại
if not os.path.exists('licenses.txt'):
    open('licenses.txt', 'a').close()

# REST API check status
@app.route('/check', methods=['GET'])
def check_status():
    return jsonify({
        "status": "ok",
        "message": "Server is running"
    })

if __name__ == '__main__':
    # Chạy Flask app trực tiếp, không dùng ngrok
    app.run(host='0.0.0.0', port=5000, debug=True)
