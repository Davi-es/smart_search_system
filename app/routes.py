from flask import Blueprint, render_template

main = Blueprint('main', __name__)

@main.route('/')
def home():
    from flask import request, redirect, url_for, flash
from werkzeug.security import generate_password_hash
from . import mysql

@main.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        role = request.form['role']
        password_hash = generate_password_hash(password)

        cur = mysql.connection.cursor()
        try:
            cur.execute("""
                INSERT INTO users (name, email, password_hash, role)
                VALUES (%s, %s, %s, %s)
            """, (name, email, password_hash, role))
            mysql.connection.commit()
            flash('User registered successfully!', 'success')
            return redirect(url_for('main.register'))
        except Exception as e:
            flash(f'Error: {str(e)}', 'danger')
        finally:
            cur.close()

    return "Smart ID System Home Page"

@main.route('/register')
def register():
    return render_template('register.html')