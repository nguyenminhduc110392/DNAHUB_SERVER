import uuid
import threading
import json
from datetime import datetime
from flask import (
    Blueprint, request, jsonify, render_template,
    redirect, url_for, flash
)

license_bp = Blueprint('license', __name__, url_prefix='/license')

LOCK = threading.Lock()
LICENSE_FILE = 'licenses.txt'
LOG_DIR = 'logs'


def _read_keys() -> list:
    try:
        with open(LICENSE_FILE, 'r') as f:
            return [line.strip() for line in f if line.strip()]
    except FileNotFoundError:
        return []


def _write_keys(keys: set):
    with open(LICENSE_FILE, 'w') as f:
        for key in sorted(keys):
            f.write(f"{key}\n")


def log_request(key: str, outcome: str):
    """Ghi log JSON mỗi khi verify hoặc revoke."""
    entry = {
        'timestamp': datetime.utcnow().isoformat(),
        'remote_addr': request.remote_addr,
        'path': request.path,
        'method': request.method,
        'payload': request.get_json(silent=True) or {},
        'outcome': outcome
    }
    log_file = f"{LOG_DIR}/{key}.log"
    with LOCK, open(log_file, 'a') as f:
        f.write(json.dumps(entry) + "\n")


@license_bp.route('/generate', methods=['POST'])
def generate_license():
    raw_key = str(uuid.uuid4())
    with LOCK:
        keys = set(_read_keys())
        keys.add(raw_key)
        _write_keys(keys)
    return jsonify({'license_key': raw_key}), 201


@license_bp.route('/verify', methods=['POST'])
def verify_license():
    data = request.get_json() or {}
    raw_key = data.get('license_key')
    if not raw_key:
        return jsonify({'valid': False, 'reason': 'missing_key'}), 400

    keys = set(_read_keys())
    if raw_key in keys:
        log_request(raw_key, 'valid')
        return jsonify({'valid': True}), 200

    log_request(raw_key, 'not_found')
    return jsonify({'valid': False, 'reason': 'not_found'}), 404


@license_bp.route('/revoke', methods=['POST'])
def revoke_license():
    data = request.get_json() or {}
    raw_key = data.get('license_key')
    if not raw_key:
        return jsonify({'revoked': False, 'reason': 'missing_key'}), 400

    with LOCK:
        keys = set(_read_keys())
        if raw_key not in keys:
            log_request(raw_key, 'revoke_not_found')
            return jsonify({'revoked': False, 'reason': 'not_found'}), 404
        keys.remove(raw_key)
        _write_keys(keys)

    log_request(raw_key, 'revoked')
    return jsonify({'revoked': True}), 200


# --- Admin UI ---

@license_bp.route('/admin', methods=['GET'])
def admin_page():
    licenses = _read_keys()
    return render_template('admin.html', licenses=licenses)


@license_bp.route('/admin/create', methods=['POST'])
def create_admin():
    raw_key = str(uuid.uuid4())
    with LOCK:
        keys = set(_read_keys())
        keys.add(raw_key)
        _write_keys(keys)
    flash(f'Created license: {raw_key}', 'success')
    return redirect(url_for('license.admin_page'))


@license_bp.route('/admin/delete', methods=['POST'])
def delete_admin():
    raw_key = request.form.get('license_key')
    if not raw_key:
        flash('No license selected', 'error')
        return redirect(url_for('license.admin_page'))

    with LOCK:
        keys = set(_read_keys())
        if raw_key in keys:
            keys.remove(raw_key)
            _write_keys(keys)
            flash(f'Revoked license: {raw_key}', 'success')
        else:
            flash(f'License not found: {raw_key}', 'error')

    return redirect(url_for('license.admin_page'))


@license_bp.route('/admin/<license_key>', methods=['GET'])
def admin_detail(license_key):
    """Hiển thị log file của license."""
    log_file = f"{LOG_DIR}/{license_key}.log"
    entries = []
    try:
        with open(log_file, 'r') as f:
            for line in f:
                entries.append(json.loads(line))
    except FileNotFoundError:
        flash('No logs for this license', 'error')
    return render_template('license_detail.html',
                           license_key=license_key,
                           entries=entries)