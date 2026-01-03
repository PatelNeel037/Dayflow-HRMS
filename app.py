from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_bcrypt import Bcrypt
from datetime import datetime, timedelta
from functools import wraps
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///hrms.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy()
db.init_app(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# Define models directly here
class User(db.Model, UserMixin):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), default='employee')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Employee(db.Model):
    __tablename__ = 'employees'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    employee_id = db.Column(db.String(50), unique=True, nullable=False)
    first_name = db.Column(db.String(100))
    last_name = db.Column(db.String(100))
    email = db.Column(db.String(120))
    phone = db.Column(db.String(20))
    address = db.Column(db.Text)
    job_title = db.Column(db.String(100))
    department = db.Column(db.String(100))
    join_date = db.Column(db.DateTime, default=datetime.utcnow)
    profile_picture = db.Column(db.String(200))
    user = db.relationship('User', backref='employee_profile')

class Attendance(db.Model):
    __tablename__ = 'attendance'
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employees.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    check_in = db.Column(db.DateTime)
    check_out = db.Column(db.DateTime)
    status = db.Column(db.String(20))
    remarks = db.Column(db.Text)
    employee = db.relationship('Employee', backref='attendance_records')

class Leave(db.Model):
    __tablename__ = 'leaves'
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employees.id'), nullable=False)
    leave_type = db.Column(db.String(50), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    reason = db.Column(db.Text)
    status = db.Column(db.String(20), default='Pending')
    approved_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    approved_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    employee = db.relationship('Employee', backref='leave_requests')
    approver = db.relationship('User', backref='approved_leaves')

class Payroll(db.Model):
    __tablename__ = 'payroll'
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employees.id'), nullable=False)
    basic_salary = db.Column(db.Float, default=0.0)
    allowances = db.Column(db.Float, default=0.0)
    deductions = db.Column(db.Float, default=0.0)
    net_salary = db.Column(db.Float, default=0.0)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    employee = db.relationship('Employee', backref='payroll_info')

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Role-based access decorator
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('Access denied. Admin privileges required.', 'danger')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

# Routes
@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        employee_id = request.form.get('employee_id')
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role', 'employee')
        
        # Validate inputs
        if User.query.filter_by(email=email).first():
            flash('Email already exists!', 'danger')
            return redirect(url_for('signup'))
        
        if User.query.filter_by(employee_id=employee_id).first():
            flash('Employee ID already exists!', 'danger')
            return redirect(url_for('signup'))
        
        # Create new user
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
        new_user = User(
            employee_id=employee_id,
            email=email,
            password=hashed_password,
            role=role
        )
        
        db.session.add(new_user)
        db.session.commit()
        
        # Create employee profile
        employee = Employee(
            user_id=new_user.id,
            employee_id=employee_id,
            email=email,
            first_name='',
            last_name='',
            phone='',
            address='',
            job_title='',
            department='',
            join_date=datetime.utcnow()
        )
        db.session.add(employee)
        db.session.commit()
        
        flash('Account created successfully! Please log in.', 'success')
        return redirect(url_for('login'))
    
    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        user = User.query.filter_by(email=email).first()
        
        if user and bcrypt.check_password_hash(user.password, password):
            login_user(user)
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password!', 'danger')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully!', 'success')
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    if current_user.role == 'admin':
        # Get only employees (exclude admins)
        employees = Employee.query.join(User).filter(User.role == 'employee').all()
        pending_leaves = Leave.query.filter_by(status='Pending').all()
        return render_template('admin_dashboard.html', employees=employees, pending_leaves=pending_leaves)
    else:
        employee = Employee.query.filter_by(user_id=current_user.id).first()
        recent_attendance = Attendance.query.filter_by(employee_id=employee.id).order_by(Attendance.date.desc()).limit(7).all()
        recent_leaves = Leave.query.filter_by(employee_id=employee.id).order_by(Leave.created_at.desc()).limit(5).all()
        return render_template('employee_dashboard.html', employee=employee, attendance=recent_attendance, leaves=recent_leaves)

@app.route('/profile')
@login_required
def profile():
    employee = Employee.query.filter_by(user_id=current_user.id).first()
    payroll = Payroll.query.filter_by(employee_id=employee.id).first()
    return render_template('profile.html', employee=employee, payroll=payroll)

@app.route('/profile/edit', methods=['GET', 'POST'])
@login_required
def edit_profile():
    employee = Employee.query.filter_by(user_id=current_user.id).first()
    
    if request.method == 'POST':
        # Employees can only edit limited fields
        if current_user.role == 'employee':
            employee.phone = request.form.get('phone')
            employee.address = request.form.get('address')
        else:
            # Admin can edit all fields
            employee.first_name = request.form.get('first_name')
            employee.last_name = request.form.get('last_name')
            employee.phone = request.form.get('phone')
            employee.address = request.form.get('address')
            employee.job_title = request.form.get('job_title')
            employee.department = request.form.get('department')
        
        db.session.commit()
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('profile'))
    
    return render_template('edit_profile.html', employee=employee)

@app.route('/attendance')
@login_required
def attendance():
    if current_user.role == 'admin':
        all_attendance = Attendance.query.order_by(Attendance.date.desc()).all()
        return render_template('attendance.html', attendance=all_attendance, is_admin=True)
    else:
        employee = Employee.query.filter_by(user_id=current_user.id).first()
        my_attendance = Attendance.query.filter_by(employee_id=employee.id).order_by(Attendance.date.desc()).all()
        return render_template('attendance.html', attendance=my_attendance, is_admin=False, employee=employee)

@app.route('/attendance/checkin', methods=['POST'])
@login_required
def checkin():
    employee = Employee.query.filter_by(user_id=current_user.id).first()
    today = datetime.now().date()
    
    existing = Attendance.query.filter_by(employee_id=employee.id, date=today).first()
    
    if existing:
        flash('Already checked in today!', 'warning')
    else:
        attendance = Attendance(
            employee_id=employee.id,
            date=today,
            check_in=datetime.now(),
            status='Present'
        )
        db.session.add(attendance)
        db.session.commit()
        flash('Checked in successfully!', 'success')
    
    return redirect(url_for('attendance'))

@app.route('/attendance/checkout', methods=['POST'])
@login_required
def checkout():
    employee = Employee.query.filter_by(user_id=current_user.id).first()
    today = datetime.now().date()
    
    attendance = Attendance.query.filter_by(employee_id=employee.id, date=today).first()
    
    if attendance and not attendance.check_out:
        attendance.check_out = datetime.now()
        db.session.commit()
        flash('Checked out successfully!', 'success')
    else:
        flash('No check-in found or already checked out!', 'warning')
    
    return redirect(url_for('attendance'))

@app.route('/leave')
@login_required
def leave():
    if current_user.role == 'admin':
        all_leaves = Leave.query.order_by(Leave.created_at.desc()).all()
        return render_template('leave.html', leaves=all_leaves, is_admin=True)
    else:
        employee = Employee.query.filter_by(user_id=current_user.id).first()
        my_leaves = Leave.query.filter_by(employee_id=employee.id).order_by(Leave.created_at.desc()).all()
        return render_template('leave.html', leaves=my_leaves, is_admin=False)

@app.route('/leave/apply', methods=['GET', 'POST'])
@login_required
def apply_leave():
    if request.method == 'POST':
        employee = Employee.query.filter_by(user_id=current_user.id).first()
        
        leave = Leave(
            employee_id=employee.id,
            leave_type=request.form.get('leave_type'),
            start_date=datetime.strptime(request.form.get('start_date'), '%Y-%m-%d'),
            end_date=datetime.strptime(request.form.get('end_date'), '%Y-%m-%d'),
            reason=request.form.get('reason'),
            status='Pending'
        )
        
        db.session.add(leave)
        db.session.commit()
        flash('Leave request submitted!', 'success')
        return redirect(url_for('leave'))
    
    return render_template('apply_leave.html')

@app.route('/leave/approve/<int:leave_id>', methods=['POST'])
@login_required
@admin_required
def approve_leave(leave_id):
    leave = Leave.query.get_or_404(leave_id)
    leave.status = 'Approved'
    leave.approved_by = current_user.id
    leave.approved_at = datetime.utcnow()
    db.session.commit()
    flash('Leave approved!', 'success')
    return redirect(url_for('leave'))

@app.route('/leave/reject/<int:leave_id>', methods=['POST'])
@login_required
@admin_required
def reject_leave(leave_id):
    leave = Leave.query.get_or_404(leave_id)
    leave.status = 'Rejected'
    leave.approved_by = current_user.id
    leave.approved_at = datetime.utcnow()
    db.session.commit()
    flash('Leave rejected!', 'warning')
    return redirect(url_for('leave'))

@app.route('/payroll')
@login_required
def payroll():
    if current_user.role == 'admin':
        all_payroll = Payroll.query.all()
        return render_template('payroll.html', payrolls=all_payroll, is_admin=True)
    else:
        employee = Employee.query.filter_by(user_id=current_user.id).first()
        my_payroll = Payroll.query.filter_by(employee_id=employee.id).first()
        return render_template('payroll.html', payroll=my_payroll, is_admin=False)

@app.route('/payroll/update/<int:employee_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def update_payroll(employee_id):
    employee = Employee.query.get_or_404(employee_id)
    payroll = Payroll.query.filter_by(employee_id=employee_id).first()
    
    if request.method == 'POST':
        if not payroll:
            payroll = Payroll(employee_id=employee_id)
            db.session.add(payroll)
        
        payroll.basic_salary = float(request.form.get('basic_salary', 0))
        payroll.allowances = float(request.form.get('allowances', 0))
        payroll.deductions = float(request.form.get('deductions', 0))
        payroll.net_salary = payroll.basic_salary + payroll.allowances - payroll.deductions
        
        db.session.commit()
        flash('Payroll updated successfully!', 'success')
        return redirect(url_for('payroll'))
    
    return render_template('update_payroll.html', employee=employee, payroll=payroll)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, port=5000)
