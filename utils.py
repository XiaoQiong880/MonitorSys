"""
工具模块：密码哈希、证据保存
"""

import hashlib
import os
from datetime import datetime
import cv2
import config


def hash_password(password, salt=None):
    """
    SHA256 加盐哈希
    返回格式: salt_hex:hash_hex 或 hash_hex（salt 为 None 时自动生成）
    """
    if salt is None:
        salt = os.urandom(16)
    elif isinstance(salt, str):
        salt = bytes.fromhex(salt)

    salted = salt + password.encode("utf-8")
    hash_bytes = hashlib.sha256(salted).digest()
    return salt.hex() + ":" + hash_bytes.hex()


def verify_password(password, stored):
    """验证密码是否匹配存储的哈希值"""
    salt_hex, _ = stored.split(":", 1)
    return hash_password(password, salt_hex) == stored


def save_evidence_frame(frame, scene, object_class):
    """
    保存报警截图到 evidence/ 目录
    返回保存路径
    """
    os.makedirs(config.EVIDENCE_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{scene}_{timestamp}_{object_class}.jpg"
    filepath = os.path.join(config.EVIDENCE_DIR, filename)
    cv2.imwrite(filepath, frame)
    return filepath
