from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
from datetime import datetime
import uuid

app = Flask(__name__)
app.config['SECRET_KEY'] = 'cayetano_heredia_secret_key_2024'
app.config['UPLOAD_FOLDER'] = 'static/uploads'

# Crear directorio de uploads si no existe
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

def init_db():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    
    # Tabla de usuarios (talleres)
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            taller TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Tabla de productos
    c.execute('''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            price DECIMAL(10,2) NOT NULL,
            category TEXT NOT NULL,
            image TEXT,
            user_id INTEGER,
            stock INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    # Tabla de pedidos
    c.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id TEXT UNIQUE NOT NULL,
            customer_name TEXT NOT NULL,
            customer_email TEXT NOT NULL,
            customer_phone TEXT NOT NULL,
            total DECIMAL(10,2) NOT NULL,
            payment_method TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Tabla de items del pedido
    c.execute('''
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id TEXT NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            price DECIMAL(10,2) NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders (order_id),
            FOREIGN KEY (product_id) REFERENCES products (id)
        )
    ''')
    
    conn.commit()
    conn.close()

@app.route('/')
def home():
    return render_template('home.html')

@app.route('/market')
def market():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    
    category = request.args.get('category', 'all')
    search = request.args.get('search', '')
    
    if category == 'all' and not search:
        c.execute('''
            SELECT p.*, u.taller 
            FROM products p 
            JOIN users u ON p.user_id = u.id 
            ORDER BY p.created_at DESC
        ''')
    elif search:
        c.execute('''
            SELECT p.*, u.taller 
            FROM products p 
            JOIN users u ON p.user_id = u.id 
            WHERE p.name LIKE ? OR p.description LIKE ?
            ORDER BY p.created_at DESC
        ''', (f'%{search}%', f'%{search}%'))
    else:
        c.execute('''
            SELECT p.*, u.taller 
            FROM products p 
            JOIN users u ON p.user_id = u.id 
            WHERE p.category = ?
            ORDER BY p.created_at DESC
        ''', (category,))
    
    products = c.fetchall()
    conn.close()
    
    return render_template('market.html', products=products, current_category=category)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = sqlite3.connect('database.db')
        c = conn.cursor()
        c.execute('SELECT * FROM users WHERE username = ?', (username,))
        user = c.fetchone()
        conn.close()
        
        if user and check_password_hash(user[3], password):
            session['user_id'] = user[0]
            session['username'] = user[1]
            session['taller'] = user[4]
            return redirect(url_for('admin'))
        else:
            flash('Usuario o contraseña incorrectos')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        taller = request.form['taller']
        
        hashed_password = generate_password_hash(password)
        
        try:
            conn = sqlite3.connect('database.db')
            c = conn.cursor()
            c.execute('INSERT INTO users (username, email, password, taller) VALUES (?, ?, ?, ?)',
                     (username, email, hashed_password, taller))
            conn.commit()
            conn.close()
            flash('Registro exitoso! Ahora puedes iniciar sesión')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('El usuario o email ya existe')
    
    return render_template('register.html')

@app.route('/admin')
def admin():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    
    # Obtener productos del taller actual
    c.execute('SELECT * FROM products WHERE user_id = ? ORDER BY created_at DESC', 
              (session['user_id'],))
    products = c.fetchall()
    
    # Obtener pedidos
    c.execute('''
        SELECT DISTINCT o.*, COUNT(oi.id) as item_count
        FROM orders o
        JOIN order_items oi ON o.order_id = oi.order_id
        JOIN products p ON oi.product_id = p.id
        WHERE p.user_id = ?
        GROUP BY o.order_id
        ORDER BY o.created_at DESC
    ''', (session['user_id'],))
    orders = c.fetchall()
    
    conn.close()
    
    return render_template('admin.html', products=products, orders=orders)

@app.route('/add_product', methods=['POST'])
def add_product():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    name = request.form['name']
    description = request.form['description']
    price = float(request.form['price'])
    category = request.form['category']
    stock = int(request.form['stock'])
    
    # Manejar imagen
    image_filename = None
    if 'image' in request.files:
        file = request.files['image']
        if file.filename != '':
            filename = secure_filename(file.filename)
            # Generar nombre único
            ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
            unique_filename = f"{uuid.uuid4().hex}.{ext}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_filename))
            image_filename = unique_filename
    
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute('''
        INSERT INTO products (name, description, price, category, image, user_id, stock) 
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (name, description, price, category, image_filename, session['user_id'], stock))
    conn.commit()
    conn.close()
    
    flash('Producto agregado exitosamente!')
    return redirect(url_for('admin'))

@app.route('/cart')
def cart():
    cart_items = session.get('cart', [])
    
    if not cart_items:
        return render_template('cart.html', cart_items=[], total=0)
    
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    
    cart_products = []
    total = 0
    
    for item in cart_items:
        c.execute('SELECT * FROM products WHERE id = ?', (item['product_id'],))
        product = c.fetchone()
        if product:
            item_total = product[3] * item['quantity']  # price * quantity
            cart_products.append({
                'product': product,
                'quantity': item['quantity'],
                'total': item_total
            })
            total += item_total
    
    conn.close()
    return render_template('cart.html', cart_items=cart_products, total=total)

@app.route('/add_to_cart', methods=['POST'])
def add_to_cart():
    product_id = int(request.form['product_id'])
    quantity = int(request.form.get('quantity', 1))
    
    if 'cart' not in session:
        session['cart'] = []
    
    # Verificar si el producto ya está en el carrito
    found = False
    for item in session['cart']:
        if item['product_id'] == product_id:
            item['quantity'] += quantity
            found = True
            break
    
    if not found:
        session['cart'].append({'product_id': product_id, 'quantity': quantity})
    
    session.modified = True
    return redirect(url_for('cart'))

@app.route('/checkout')
def checkout():
    cart_items = session.get('cart', [])
    if not cart_items:
        return redirect(url_for('market'))
    
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    
    cart_products = []
    total = 0
    
    for item in cart_items:
        c.execute('SELECT * FROM products WHERE id = ?', (item['product_id'],))
        product = c.fetchone()
        if product:
            item_total = product[3] * item['quantity']
            cart_products.append({
                'product': product,
                'quantity': item['quantity'],
                'total': item_total
            })
            total += item_total
    
    conn.close()
    return render_template('checkout.html', cart_items=cart_products, total=total)

@app.route('/process_order', methods=['POST'])
def process_order():
    cart_items = session.get('cart', [])
    if not cart_items:
        return redirect(url_for('market'))
    
    # Generar ID único para el pedido
    order_id = f"ORDER-{uuid.uuid4().hex[:8].upper()}"
    
    customer_name = request.form['name']
    customer_email = request.form['email']
    customer_phone = request.form['phone']
    payment_method = request.form['payment_method']
    
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    
    # Calcular total
    total = 0
    for item in cart_items:
        c.execute('SELECT price FROM products WHERE id = ?', (item['product_id'],))
        price = c.fetchone()[0]
        total += price * item['quantity']
    
    # Crear orden
    c.execute('''
        INSERT INTO orders (order_id, customer_name, customer_email, customer_phone, total, payment_method) 
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (order_id, customer_name, customer_email, customer_phone, total, payment_method))
    
    # Agregar items de la orden
    for item in cart_items:
        c.execute('SELECT price FROM products WHERE id = ?', (item['product_id'],))
        price = c.fetchone()[0]
        c.execute('''
            INSERT INTO order_items (order_id, product_id, quantity, price) 
            VALUES (?, ?, ?, ?)
        ''', (order_id, item['product_id'], item['quantity'], price))
    
    conn.commit()
    conn.close()
    
    # Limpiar carrito
    session.pop('cart', None)
    
    return render_template('confirmation.html', order_id=order_id, total=total, payment_method=payment_method)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))

@app.route('/remove_from_cart/<int:product_id>')
def remove_from_cart(product_id):
    if 'cart' in session:
        session['cart'] = [item for item in session['cart'] if item['product_id'] != product_id]
        session.modified = True
    return redirect(url_for('cart'))

@app.route('/edit_product/<int:product_id>', methods=['GET', 'POST'])
def edit_product(product_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    
    # Verificar que el producto pertenece al usuario actual
    c.execute('SELECT * FROM products WHERE id = ? AND user_id = ?', (product_id, session['user_id']))
    product = c.fetchone()
    
    if not product:
        flash('Producto no encontrado o no tienes permisos para editarlo')
        return redirect(url_for('admin'))
    
    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        price = float(request.form['price'])
        category = request.form['category']
        stock = int(request.form['stock'])
        
        # Manejar imagen nueva
        image_filename = product[5]  # Mantener imagen actual por defecto
        if 'image' in request.files:
            file = request.files['image']
            if file.filename != '':
                # Eliminar imagen anterior si existe
                if product[5]:
                    old_image_path = os.path.join(app.config['UPLOAD_FOLDER'], product[5])
                    if os.path.exists(old_image_path):
                        os.remove(old_image_path)
                
                # Guardar nueva imagen
                filename = secure_filename(file.filename)
                ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
                unique_filename = f"{uuid.uuid4().hex}.{ext}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_filename))
                image_filename = unique_filename
        
        # Actualizar producto
        c.execute('''
            UPDATE products 
            SET name = ?, description = ?, price = ?, category = ?, image = ?, stock = ?
            WHERE id = ? AND user_id = ?
        ''', (name, description, price, category, image_filename, stock, product_id, session['user_id']))
        
        conn.commit()
        conn.close()
        
        flash('Producto actualizado exitosamente!')
        return redirect(url_for('admin'))
    
    conn.close()
    return render_template('edit_product.html', product=product)

@app.route('/delete_product/<int:product_id>')
def delete_product(product_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    
    # Verificar que el producto pertenece al usuario actual
    c.execute('SELECT * FROM products WHERE id = ? AND user_id = ?', (product_id, session['user_id']))
    product = c.fetchone()
    
    if not product:
        flash('Producto no encontrado o no tienes permisos para eliminarlo')
        return redirect(url_for('admin'))
    
    # Eliminar imagen si existe
    if product[5]:
        image_path = os.path.join(app.config['UPLOAD_FOLDER'], product[5])
        if os.path.exists(image_path):
            os.remove(image_path)
    
    # Eliminar producto
    c.execute('DELETE FROM products WHERE id = ? AND user_id = ?', (product_id, session['user_id']))
    conn.commit()
    conn.close()
    
    flash('Producto eliminado exitosamente!')
    return redirect(url_for('admin'))

@app.route('/toggle_product_status/<int:product_id>')
def toggle_product_status(product_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    
    # Verificar que el producto pertenece al usuario actual
    c.execute('SELECT * FROM products WHERE id = ? AND user_id = ?', (product_id, session['user_id']))
    product = c.fetchone()
    
    if not product:
        flash('Producto no encontrado')
        return redirect(url_for('admin'))
    
    # Alternar estado (por ahora solo manejamos stock)
    new_stock = 0 if product[7] > 0 else 1
    c.execute('UPDATE products SET stock = ? WHERE id = ? AND user_id = ?', 
              (new_stock, product_id, session['user_id']))
    
    conn.commit()
    conn.close()
    
    status = "desactivado" if new_stock == 0 else "activado"
    flash(f'Producto {status} exitosamente!')
    return redirect(url_for('admin'))

if __name__ == '__main__':
    init_db()
    app.run(debug=True)