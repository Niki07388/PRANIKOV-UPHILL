
from flask import Flask, request, jsonify
from werkzeug.utils import secure_filename
import os
from sqlalchemy import text
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
from datetime import datetime, timedelta
from typing import Optional
import re
import bcrypt
import secrets

# Initialize Flask app
app = Flask(__name__)

# Configuration
app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://uphill_user:1234@localhost:5432/pranikov_db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'uphill_secret_key_2024'
app.config['JWT_SECRET_KEY'] = 'uphill_jwt_secret_2024'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(days=30)

# Initialize extensions
db = SQLAlchemy(app)
CORS(
    app,
    resources={r"/api/*": {"origins": "*"}},
    supports_credentials=False,
    expose_headers=["Authorization"],
    allow_headers=["Content-Type", "Authorization"],
)
jwt = JWTManager(app)

# ================== MODELS ==================

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.String(36), primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # patient, doctor, admin
    phone = db.Column(db.String(20))
    phone_verified = db.Column(db.Boolean, default=False)
    phone_otp_hash = db.Column(db.Text)
    phone_otp_expires = db.Column(db.DateTime)
    phone_otp_attempts = db.Column(db.Integer, default=0)
    phone_otp_last_sent = db.Column(db.DateTime)
    date_of_birth = db.Column(db.Date)
    address = db.Column(db.Text)
    image_url = db.Column(db.String(500))
    
    # Doctor-specific fields
    specialization = db.Column(db.String(100))
    license = db.Column(db.String(50))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'email': self.email,
            'name': self.name,
            'role': self.role,
            'phone': self.phone,
            'phoneVerified': self.phone_verified,
            'dateOfBirth': self.date_of_birth.isoformat() if self.date_of_birth else None,
            'address': self.address,
            'specialization': self.specialization,
            'license': self.license,
            'imageUrl': self.image_url
        }

class Appointment(db.Model):
    __tablename__ = 'appointments'
    
    id = db.Column(db.String(36), primary_key=True)
    patient_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    doctor_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    time = db.Column(db.String(10), nullable=False)
    status = db.Column(db.String(20), default='scheduled')  # scheduled, completed, cancelled, waiting, in_room
    visit_type = db.Column(db.String(20), default='in_person')  # in_person, tele
    reason = db.Column(db.Text)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    patient = db.relationship('User', foreign_keys=[patient_id], backref='patient_appointments')
    doctor = db.relationship('User', foreign_keys=[doctor_id], backref='doctor_appointments')
    
    def to_dict(self):
        return {
            'id': self.id,
            'patientId': self.patient_id,
            'patientName': self.patient.name,
            'doctorId': self.doctor_id,
            'doctorName': self.doctor.name,
            'date': self.date.isoformat(),
            'time': self.time,
            'status': self.status,
            'visitType': self.visit_type,
            'reason': self.reason,
            'notes': self.notes
        }

class Prescription(db.Model):
    __tablename__ = 'prescriptions'
    
    id = db.Column(db.String(36), primary_key=True)
    patient_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    doctor_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    medication = db.Column(db.String(200), nullable=False)
    dosage = db.Column(db.String(100), nullable=False)
    frequency = db.Column(db.String(100), nullable=False)
    duration = db.Column(db.String(100), nullable=False)
    notes = db.Column(db.Text)
    date = db.Column(db.Date, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    refills_remaining = db.Column(db.Integer, default=0)
    interactions = db.Column(db.JSON)
    
    patient = db.relationship('User', foreign_keys=[patient_id], backref='patient_prescriptions')
    doctor = db.relationship('User', foreign_keys=[doctor_id], backref='doctor_prescriptions')
    
    def to_dict(self):
        return {
            'id': self.id,
            'patientId': self.patient_id,
            'patientName': self.patient.name,
            'doctorId': self.doctor_id,
            'doctorName': self.doctor.name,
            'medication': self.medication,
            'dosage': self.dosage,
            'frequency': self.frequency,
            'duration': self.duration,
            'date': self.date.isoformat(),
            'notes': self.notes,
            'refillsRemaining': self.refills_remaining,
            'interactions': self.interactions
        }

class HealthRecord(db.Model):
    __tablename__ = 'health_records'
    
    id = db.Column(db.String(36), primary_key=True)
    patient_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    doctor_id = db.Column(db.String(36), db.ForeignKey('users.id'))
    date = db.Column(db.Date, default=datetime.utcnow)
    type = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    attachments = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    patient = db.relationship('User', foreign_keys=[patient_id], backref='health_records')
    doctor = db.relationship('User', foreign_keys=[doctor_id])
    
    def to_dict(self):
        return {
            'id': self.id,
            'patientId': self.patient_id,
            'doctorId': self.doctor_id,
            'doctorName': self.doctor.name if self.doctor else None,
            'date': self.date.isoformat(),
            'type': self.type,
            'description': self.description,
            'attachments': self.attachments
        }

class PharmacyProduct(db.Model):
    __tablename__ = 'pharmacy_products'
    
    id = db.Column(db.String(36), primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    price = db.Column(db.Float, nullable=False)
    category = db.Column(db.String(100))
    in_stock = db.Column(db.Boolean, default=True)
    image_url = db.Column(db.String(500))
    prescription_required = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'price': self.price,
            'category': self.category,
            'inStock': self.in_stock,
            'imageUrl': self.image_url,
            'prescriptionRequired': self.prescription_required
        }

class Order(db.Model):
    __tablename__ = 'orders'
    
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    total = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, processing, shipped, delivered
    shipping_address = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref='orders')
    items = db.relationship('OrderItem', backref='order', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'userId': self.user_id,
            'total': self.total,
            'status': self.status,
            'shippingAddress': self.shipping_address,
            'date': self.created_at.isoformat(),
            'items': [item.to_dict() for item in self.items]
        }

class OrderItem(db.Model):
    __tablename__ = 'order_items'
    
    id = db.Column(db.String(36), primary_key=True)
    order_id = db.Column(db.String(36), db.ForeignKey('orders.id'), nullable=False)
    product_id = db.Column(db.String(36), db.ForeignKey('pharmacy_products.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, nullable=False)
    
    product = db.relationship('PharmacyProduct')
    
    def to_dict(self):
        return {
            'productId': self.product_id,
            'productName': self.product.name,
            'quantity': self.quantity,
            'price': self.price
        }

# ================== AGENT CONVERSATIONS ==================

class Conversation(db.Model):
    __tablename__ = 'conversations'

    id = db.Column(db.String(36), primary_key=True)
    # The customer/user tied to this conversation (optional for leads)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'))
    # Assigned agent (user with role 'agent')
    agent_id = db.Column(db.String(36), db.ForeignKey('users.id'))
    status = db.Column(db.String(20), default='open')  # open, closed
    source = db.Column(db.String(20), default='sms')   # sms, web, other
    subject = db.Column(db.String(200))
    customer_phone = db.Column(db.String(30))          # E.164 or raw
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = db.relationship('User', foreign_keys=[user_id])
    agent = db.relationship('User', foreign_keys=[agent_id])

    def to_dict(self):
        return {
            'id': self.id,
            'userId': self.user_id,
            'agentId': self.agent_id,
            'status': self.status,
            'source': self.source,
            'subject': self.subject,
            'customerPhone': self.customer_phone,
            'createdAt': self.created_at.isoformat(),
            'updatedAt': self.updated_at.isoformat(),
        }

class Message(db.Model):
    __tablename__ = 'messages'

    id = db.Column(db.String(36), primary_key=True)
    conversation_id = db.Column(db.String(36), db.ForeignKey('conversations.id'), nullable=False)
    sender_type = db.Column(db.String(20), nullable=False)  # user, agent, system, twilio
    direction = db.Column(db.String(10), nullable=False)    # inbound, outbound
    body = db.Column(db.Text, nullable=False)
    from_number = db.Column(db.String(30))
    to_number = db.Column(db.String(30))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    conversation = db.relationship('Conversation', backref='messages')

    def to_dict(self):
        return {
            'id': self.id,
            'conversationId': self.conversation_id,
            'senderType': self.sender_type,
            'direction': self.direction,
            'body': self.body,
            'from': self.from_number,
            'to': self.to_number,
            'createdAt': self.created_at.isoformat(),
        }

# ================== AI ASSISTANTS ==================

class Assistant(db.Model):
    __tablename__ = 'assistants'

    id = db.Column(db.String(36), primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    enabled = db.Column(db.Boolean, default=True)
    skills = db.Column(db.JSON)  # e.g., {"appointments_review": true, "orders_review": true}
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'enabled': self.enabled,
            'skills': self.skills or {},
            'createdAt': self.created_at.isoformat(),
        }


class AssistantRun(db.Model):
    __tablename__ = 'assistant_runs'

    id = db.Column(db.String(36), primary_key=True)
    assistant_id = db.Column(db.String(36), db.ForeignKey('assistants.id'), nullable=False)
    task = db.Column(db.String(50), nullable=False)  # appointments_review, orders_review
    status = db.Column(db.String(20), default='completed')  # completed, failed
    result = db.Column(db.JSON)  # structured output
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    assistant = db.relationship('Assistant', backref='runs')

    def to_dict(self):
        return {
            'id': self.id,
            'assistantId': self.assistant_id,
            'task': self.task,
            'status': self.status,
            'result': self.result or {},
            'createdAt': self.created_at.isoformat(),
        }


# Assistants: list/create (admin only)
@app.route('/api/assistants', methods=['GET', 'POST'])
@jwt_required()
def assistants_collection():
    try:
        current_user = User.query.get(get_jwt_identity())
        if not current_user or current_user.role != 'admin':
            return jsonify({'message': 'Unauthorized'}), 403

        if request.method == 'GET':
            items = Assistant.query.all()
            return jsonify([a.to_dict() for a in items]), 200

        # POST create
        data = request.get_json() or {}
        name = data.get('name')
        if not name:
            return jsonify({'message': 'name is required'}), 400
        a = Assistant(
            id=generate_id(),
            name=name,
            description=data.get('description') or '',
            enabled=True,
            skills=data.get('skills') or {'appointments_review': True, 'orders_review': True},
        )
        db.session.add(a)
        db.session.commit()
        return jsonify(a.to_dict()), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500


# Assistants: run a task (admin only)
@app.route('/api/assistants/<assistant_id>/run', methods=['POST'])
@jwt_required()
def assistants_run(assistant_id):
    try:
        current_user = User.query.get(get_jwt_identity())
        if not current_user or current_user.role != 'admin':
            return jsonify({'message': 'Unauthorized'}), 403

        assistant = Assistant.query.get(assistant_id)
        if not assistant or not assistant.enabled:
            return jsonify({'message': 'Assistant not found or disabled'}), 404

        data = request.get_json() or {}
        task = data.get('task')
        if not task:
            return jsonify({'message': 'task is required'}), 400
        if assistant.skills and not assistant.skills.get(task, False):
            return jsonify({'message': f'Assistant does not have skill: {task}'}), 400

        # Execute simple built-in tasks using existing models
        result = {}
        if task == 'appointments_review':
            appts = Appointment.query.all()
            by_status = {}
            upcoming = []
            today = datetime.utcnow().date()
            for a in appts:
                by_status[a.status] = by_status.get(a.status, 0) + 1
                try:
                    d = a.date if isinstance(a.date, datetime) else a.date
                    if d and d >= today and (d - today).days <= 7:
                        upcoming.append({'id': a.id, 'date': a.date.isoformat(), 'time': a.time, 'patientName': a.patient.name, 'doctorName': a.doctor.name})
                except Exception:
                    pass
            result = {
                'summary': {
                    'total': len(appts),
                    'byStatus': by_status,
                    'upcoming7d': upcoming,
                },
                'suggestions': [
                    'Confirm upcoming appointments within 48 hours.',
                    'Follow up on cancelled appointments for rescheduling.',
                ],
            }
        elif task == 'orders_review':
            orders = Order.query.all()
            by_status = {}
            delayed = []
            pending_processing = []
            now = datetime.utcnow()
            for o in orders:
                by_status[o.status] = by_status.get(o.status, 0) + 1
                try:
                    created = o.created_at if isinstance(o.created_at, datetime) else datetime.utcnow()
                    age_days = (now - created).days
                    details = {
                        'id': o.id,
                        'ageDays': age_days,
                        'status': o.status,
                        'total': o.total,
                        'userId': o.user_id,
                        'userName': o.user.name if o.user else None,
                        'userPhone': o.user.phone if o.user else None,
                    }
                    if o.status in ('pending', 'processing'):
                        pending_processing.append(details)
                        if age_days > 2:
                            delayed.append(details)
                except Exception:
                    pass
            result = {
                'summary': {
                    'total': len(orders),
                    'byStatus': by_status,
                    'delayed': delayed,
                    'pendingProcessing': pending_processing,
                },
                'suggestions': [
                    'Prioritize delayed orders older than 2 days.',
                    'Notify customers of shipping updates.',
                ],
            }
        elif task == 'waiting_list_confirm':
            waiting = Appointment.query.filter_by(status='waiting').all()
            items = []
            by_doctor = {}
            for a in waiting:
                by_doctor[a.doctor_id] = by_doctor.get(a.doctor_id, 0) + 1
                items.append({
                    'appointmentId': a.id,
                    'patientName': a.patient.name,
                    'phone': a.patient.phone,
                    'doctorName': a.doctor.name,
                    'date': a.date.isoformat() if a.date else None,
                    'time': a.time,
                    'message': f"Hi {a.patient.name}, please confirm your place on the waiting list for Dr. {a.doctor.name} at {a.time} on {a.date.isoformat() if a.date else 'TBD'}. Reply YES to confirm.",
                })
            result = {
                'summary': {
                    'totalWaiting': len(waiting),
                    'byDoctor': by_doctor,
                },
                'actions': {
                    'sendConfirmations': items,
                },
            }
        elif task == 'appointments_reschedule':
            cancelled = Appointment.query.filter_by(status='cancelled').all()
            suggestions = []
            today = datetime.utcnow().date()
            for a in cancelled:
                day_options = []
                for offset in range(1, 8):
                    day = today + timedelta(days=offset)
                    appts = Appointment.query.filter_by(doctor_id=a.doctor_id).all()
                    occupied = set()
                    for ap in appts:
                        if ap.date and ap.time and ap.status != 'cancelled':
                            d = ap.date if not isinstance(ap.date, datetime) else ap.date.date()
                            if d == day:
                                occupied.add(ap.time)
                    slots = []
                    t = datetime.combine(day, datetime.min.time()).replace(hour=9, minute=0)
                    end = datetime.combine(day, datetime.min.time()).replace(hour=17, minute=0)
                    while t < end:
                        hhmm = t.strftime('%H:%M')
                        if hhmm not in occupied:
                            slots.append(hhmm)
                        t += timedelta(minutes=30)
                    if slots:
                        day_options.append({'date': day.isoformat(), 'slots': slots[:6]})
                suggestions.append({
                    'appointmentId': a.id,
                    'patientName': a.patient.name,
                    'phone': a.patient.phone,
                    'doctorName': a.doctor.name,
                    'rescheduleOptions': day_options,
                    'message': (day_options and (
                        f"Hi {a.patient.name}, here are new times with Dr. {a.doctor.name}: " + ', '.join([f"{opt['date']} {opt['slots'][0]}" for opt in day_options[:3]])
                    )) or "We will notify you when new slots are available.",
                })
            result = {
                'summary': {
                    'totalCancelled': len(cancelled),
                },
                'suggestions': suggestions,
            }
        elif task == 'orders_followup':
            orders = Order.query.all()
            followups = []
            now = datetime.utcnow()
            for o in orders:
                created = o.created_at if isinstance(o.created_at, datetime) else now
                age_days = (now - created).days
                if o.status in ('pending', 'processing') and age_days >= 3:
                    phone = o.user.phone if hasattr(o, 'user') else None
                    followups.append({
                        'orderId': o.id,
                        'userId': o.user_id,
                        'phone': phone,
                        'ageDays': age_days,
                        'status': o.status,
                        'message': f"Your order {o.id} is in {o.status}. Expected update soon. Reply HELP for support.",
                    })
            result = {
                'summary': {
                    'totalFollowups': len(followups),
                },
                'actions': {
                    'sendOrderFollowups': followups,
                },
            }
        elif task == 'phone_verification_review':
            users = User.query.all()
            targets = []
            for u in users:
                if u.phone and not u.phone_verified:
                    targets.append({
                        'userId': u.id,
                        'name': u.name,
                        'phone': u.phone,
                        'message': f"Hi {u.name}, please verify your phone number to receive appointment updates.",
                    })
            result = {
                'summary': {
                    'unverifiedCount': len(targets),
                },
                'actions': {
                    'sendVerificationReminders': targets,
                },
            }
        else:
            return jsonify({'message': f'Unknown task: {task}'}), 400

        run = AssistantRun(id=generate_id(), assistant_id=assistant.id, task=task, status='completed', result=result)
        db.session.add(run)
        db.session.commit()
        return jsonify(run.to_dict()), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500

# ================== HELPER FUNCTIONS ==================

def generate_id():
    import uuid
    return str(uuid.uuid4())

def hash_password(password):
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def check_password(password, hashed):
    return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))

# Ensure phone verification columns exist (idempotent)
def ensure_phone_columns():
    try:
        with db.engine.begin() as conn:
            conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS phone_verified BOOLEAN DEFAULT FALSE;"))
            conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS phone_otp_hash TEXT;"))
            conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS phone_otp_expires TIMESTAMP;"))
            conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS phone_otp_attempts INTEGER DEFAULT 0;"))
            conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS phone_otp_last_sent TIMESTAMP;"))
    except Exception as e:
        print(f"Failed to ensure phone verification columns: {e}")

# ================== TWILIO INTEGRATION ==================
try:
    from twilio.rest import Client as TwilioClient
except Exception:
    TwilioClient = None  # Will be None if dependency not installed

_twilio_client: Optional[object] = None

def _get_twilio_client():
    """Lazy-initialize Twilio client from environment variables."""
    global _twilio_client
    if _twilio_client is not None:
        return _twilio_client
    if TwilioClient is None:
        return None
    sid = os.environ.get('TWILIO_ACCOUNT_SID')
    token = os.environ.get('TWILIO_AUTH_TOKEN')
    if not sid or not token:
        return None
    try:
        _twilio_client = TwilioClient(sid, token)
        return _twilio_client
    except Exception as e:
        print(f"Failed to init Twilio client: {e}")
        return None

def _normalize_phone_e164(phone: str) -> Optional[str]:
    """Best-effort normalize to E.164. If phone starts with '+', assume it's correct.
    Otherwise, prefix with DEFAULT_COUNTRY_CODE if present, else '+'.
    Returns None if no digits found.
    """
    if not phone:
        return None
    phone = phone.strip()
    if phone.startswith('+'):
        return phone
    digits = re.sub(r"[^0-9]", "", phone)
    if not digits:
        return None
    cc = os.environ.get('DEFAULT_COUNTRY_CODE')
    if cc:
        cc = cc.strip()
        if cc.startswith('+'):
            return f"{cc}{digits}"
        return f"+{cc}{digits}"
    return f"+{digits}"

def send_sms_via_twilio(to_phone: str, body: str) -> bool:
    """Send an SMS using Twilio. Returns True on success, False otherwise."""
    client = _get_twilio_client()
    if client is None:
        return False
    from_number = os.environ.get('TWILIO_PHONE_NUMBER')
    messaging_service_sid = os.environ.get('TWILIO_MESSAGING_SERVICE_SID')
    to_e164 = _normalize_phone_e164(to_phone)
    if not to_e164:
        return False
    try:
        if messaging_service_sid:
            client.messages.create(
                messaging_service_sid=messaging_service_sid,
                to=to_e164,
                body=body,
            )
        elif from_number:
            client.messages.create(
                from_=from_number,
                to=to_e164,
                body=body,
            )
        else:
            # No sender configured
            return False
        return True
    except Exception as e:
        print(f"Twilio SMS send failed: {e}")
        return False

# ================== AUTH ROUTES ==================

@app.route('/api/register', methods=['POST'])
def register():
    try:
        data = request.get_json()
        
        # Check if user already exists
        if User.query.filter_by(email=data['email']).first():
            return jsonify({'message': 'Email already registered'}), 400
        
        # Create new user
        user = User(
            id=generate_id(),
            email=data['email'],
            password_hash=hash_password(data['password']),
            name=data['name'],
            role=data.get('role', 'patient'),
            phone=data.get('phone'),
            specialization=data.get('specialization'),
            license=data.get('license')
        )
        
        db.session.add(user)
        db.session.commit()
        
        # Create access token
        access_token = create_access_token(identity=user.id)
        
        return jsonify({
            'token': access_token,
            'user': user.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500

@app.route('/api/login', methods=['POST'])
def login():
    try:
        data = request.get_json()
        
        user = User.query.filter_by(email=data['email']).first()
        
        if not user or not check_password(data['password'], user.password_hash):
            return jsonify({'message': 'Invalid email or password'}), 401
        
        access_token = create_access_token(identity=user.id)
        
        return jsonify({
            'token': access_token,
            'user': user.to_dict()
        }), 200
        
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@app.route('/api/profile', methods=['GET'])
@jwt_required()
def get_profile():
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'message': 'User not found'}), 404
        
        return jsonify(user.to_dict()), 200
        
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@app.route('/api/profile', methods=['PUT'])
@jwt_required()
def update_profile():
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)

        if not user:
            return jsonify({'message': 'User not found'}), 404

        data = request.get_json() or {}
        # Basic fields
        user.name = data.get('name', user.name)
        ensure_phone_columns()
        incoming_phone = data.get('phone')
        if incoming_phone is not None and incoming_phone != user.phone:
            user.phone = incoming_phone
            user.phone_verified = False
            user.phone_otp_hash = None
            user.phone_otp_expires = None
            user.phone_otp_attempts = 0
            user.phone_otp_last_sent = None
        user.address = data.get('address', user.address)
        # Optional: dateOfBirth in ISO format
        dob = data.get('dateOfBirth')
        if dob:
            try:
                user.date_of_birth = datetime.fromisoformat(dob).date()
            except Exception:
                pass
        # Doctor-specific
        user.specialization = data.get('specialization', user.specialization)
        user.license = data.get('license', user.license)

        db.session.commit()
        return jsonify(user.to_dict()), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500

@app.route('/api/profile/avatar', methods=['POST'])
@jwt_required()
def upload_avatar():
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)

        if not user:
            return jsonify({'message': 'User not found'}), 404

        if 'avatar' not in request.files:
            return jsonify({'message': 'No file part "avatar" provided'}), 400

        file = request.files['avatar']
        if file.filename == '':
            return jsonify({'message': 'No selected file'}), 400

        filename = secure_filename(file.filename)
        # Restrict extensions
        allowed_ext = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}
        _, ext = os.path.splitext(filename)
        if ext.lower() not in allowed_ext:
            return jsonify({'message': 'Unsupported file type'}), 400

        # Ensure uploads directory exists
        upload_dir = os.path.join(os.path.dirname(__file__), 'static', 'Uploads')
        os.makedirs(upload_dir, exist_ok=True)

        # Unique filename per user
        ts = datetime.utcnow().strftime('%Y%m%d%H%M%S')
        final_name = f"avatar_{user_id}_{ts}{ext.lower()}"
        save_path = os.path.join(upload_dir, final_name)
        file.save(save_path)

        # URL for client
        image_url = f"/static/Uploads/{final_name}"
        user.image_url = image_url
        db.session.commit()

        return jsonify({'imageUrl': image_url, 'user': user.to_dict()}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500
@app.route('/api/phone/status', methods=['GET'])
@jwt_required()
def phone_status():
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        if not user:
            return jsonify({'message': 'User not found'}), 404
        return jsonify({'phone': user.phone, 'verified': bool(user.phone_verified)}), 200
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@app.route('/api/phone/send-otp', methods=['POST'])
@jwt_required()
def phone_send_otp():
    try:
        ensure_phone_columns()
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        if not user:
            return jsonify({'message': 'User not found'}), 404

        data = request.get_json() or {}
        phone = data.get('phone', user.phone)
        if not phone:
            return jsonify({'message': 'Phone number required'}), 400

        digits = ''.join([c for c in phone if c.isdigit()])
        if len(digits) < 10 or len(digits) > 15:
            return jsonify({'message': 'Invalid phone number'}), 400

        if phone != user.phone:
            user.phone = phone
            user.phone_verified = False

        now = datetime.utcnow()
        if user.phone_otp_last_sent and (now - user.phone_otp_last_sent).total_seconds() < 60:
            return jsonify({'message': 'OTP recently sent. Please wait before resending.'}), 429

        otp = ''.join(secrets.choice('0123456789') for _ in range(6))
        otp_hash = bcrypt.hashpw(otp.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        user.phone_otp_hash = otp_hash
        user.phone_otp_expires = now + timedelta(minutes=10)
        user.phone_otp_attempts = 0
        user.phone_otp_last_sent = now

        db.session.commit()
        dev_mode = (os.environ.get('OTP_DEV_MODE', '').lower() == 'true') or app.config.get('DEBUG')
        if dev_mode:
            try:
                print(f"[DEV] OTP for user {user.id}: {otp}")
            except Exception:
                pass
            return jsonify({'message': 'OTP sent', 'devOtp': otp}), 200

        # Production path: send via Twilio
        sms_body = f"Your verification code is {otp}"
        sent = send_sms_via_twilio(phone, sms_body)
        if not sent:
            return jsonify({'message': 'Failed to send OTP via SMS. Check Twilio configuration.'}), 500
        return jsonify({'message': 'OTP sent'}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500


@app.route('/api/phone/verify-otp', methods=['POST'])
@jwt_required()
def phone_verify_otp():
    try:
        ensure_phone_columns()
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        if not user:
            return jsonify({'message': 'User not found'}), 404

        data = request.get_json() or {}
        otp = str(data.get('otp', ''))
        if not otp.isdigit() or len(otp) != 6:
            return jsonify({'message': 'Invalid OTP format'}), 400

        if not user.phone_otp_hash or not user.phone_otp_expires:
            return jsonify({'message': 'No active OTP. Please resend.'}), 400

        if datetime.utcnow() > user.phone_otp_expires:
            user.phone_otp_hash = None
            user.phone_otp_expires = None
            db.session.commit()
            return jsonify({'message': 'OTP expired. Please resend.'}), 400

        if user.phone_otp_attempts is not None and user.phone_otp_attempts >= 5:
            user.phone_otp_hash = None
            user.phone_otp_expires = None
            user.phone_otp_attempts = 0
            db.session.commit()
            return jsonify({'message': 'Too many attempts. OTP reset. Please resend.'}), 429

        valid = bcrypt.checkpw(otp.encode('utf-8'), user.phone_otp_hash.encode('utf-8'))
        if not valid:
            user.phone_otp_attempts = (user.phone_otp_attempts or 0) + 1
            db.session.commit()
            return jsonify({'message': 'Incorrect OTP'}), 401

        user.phone_verified = True
        user.phone_otp_hash = None
        user.phone_otp_expires = None
        user.phone_otp_attempts = 0
        user.phone_otp_last_sent = None
        db.session.commit()
        return jsonify({'message': 'Phone verified', 'verified': True}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500

@app.route('/api/phone/verify-otp', methods=['OPTIONS'])
def phone_verify_otp_options():
    return ('', 204)

# ================== TWILIO WEBHOOK & MESSAGING ==================

@app.route('/api/twilio/inbound', methods=['POST'])
def twilio_inbound():
    """Webhook to receive inbound SMS from Twilio.
    Configure this URL in the Twilio console for the phone number or messaging service.
    """
    try:
        # Twilio sends application/x-www-form-urlencoded
        from_number = request.form.get('From')
        to_number = request.form.get('To')
        body = request.form.get('Body', '')
        print(f"[Twilio inbound] From={from_number} To={to_number} Body={body}")

        # Normalize phone for lookup
        from_e164 = _normalize_phone_e164(from_number or '') or from_number

        # Try to find an existing conversation by customer_phone
        convo = Conversation.query.filter_by(customer_phone=from_e164).order_by(Conversation.created_at.desc()).first()
        if not convo:
            # Try to find a user by phone
            user = User.query.filter((User.phone == from_e164) | (User.phone == from_number)).first()
            convo = Conversation(
                id=generate_id(),
                user_id=user.id if user else None,
                agent_id=None,
                status='open',
                source='sms',
                subject=None,
                customer_phone=from_e164 or from_number,
            )
            db.session.add(convo)
            db.session.commit()

        msg = Message(
            id=generate_id(),
            conversation_id=convo.id,
            sender_type='twilio',
            direction='inbound',
            body=body,
            from_number=from_number,
            to_number=to_number,
        )
        db.session.add(msg)
        db.session.commit()

        return ('OK', 200)
    except Exception as e:
        print(f"Twilio inbound error: {e}")
        return ('', 500)

@app.route('/api/messages/send', methods=['POST'])
@jwt_required()
def send_message_api():
    """Admin API to send an arbitrary SMS message to a phone number."""
    try:
        current_user_id = get_jwt_identity()
        current_user = User.query.get(current_user_id)
        if not current_user or current_user.role != 'admin':
            return jsonify({'message': 'Unauthorized'}), 403

        data = request.get_json() or {}
        to = data.get('to')
        body = data.get('body')
        if not to or not body:
            return jsonify({'message': 'Missing "to" or "body"'}), 400

        sent = send_sms_via_twilio(to, body)
        if not sent:
            return jsonify({'message': 'Failed to send SMS. Check Twilio configuration.'}), 500
        # Link to existing conversation by phone if present
        to_e164 = _normalize_phone_e164(to) or to
        convo = Conversation.query.filter_by(customer_phone=to_e164).order_by(Conversation.created_at.desc()).first()
        if convo is None:
            convo = Conversation(
                id=generate_id(),
                user_id=None,
                agent_id=current_user_id,
                status='open',
                source='sms',
                subject=None,
                customer_phone=to_e164,
            )
            db.session.add(convo)
            db.session.commit()
        msg = Message(
            id=generate_id(),
            conversation_id=convo.id,
            sender_type='agent',
            direction='outbound',
            body=body,
            from_number=os.environ.get('TWILIO_PHONE_NUMBER'),
            to_number=to,
        )
        db.session.add(msg)
        db.session.commit()
        return jsonify({'message': 'SMS sent', 'conversationId': convo.id}), 200
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@app.route('/api/agents', methods=['GET'])
@jwt_required()
def list_agents():
    try:
        current_user_id = get_jwt_identity()
        current_user = User.query.get(current_user_id)
        if not current_user or current_user.role not in ['admin', 'agent']:
            return jsonify({'message': 'Unauthorized'}), 403
        agents = User.query.filter_by(role='agent').all()
        return jsonify([a.to_dict() for a in agents]), 200
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@app.route('/api/conversations', methods=['GET'])
@jwt_required()
def get_conversations():
    try:
        current_user_id = get_jwt_identity()
        current_user = User.query.get(current_user_id)
        if not current_user:
            return jsonify({'message': 'Unauthorized'}), 403
        # Admin sees all; agent sees assigned or unassigned; patient sees their own
        q = Conversation.query
        if current_user.role == 'admin':
            pass
        elif current_user.role == 'agent':
            q = q.filter((Conversation.agent_id == current_user_id) | (Conversation.agent_id.is_(None)))
        else:
            q = q.filter(Conversation.user_id == current_user_id)
        convos = q.order_by(Conversation.updated_at.desc()).all()
        return jsonify([c.to_dict() for c in convos]), 200
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@app.route('/api/conversations/<conversation_id>/assign', methods=['POST'])
@jwt_required()
def assign_conversation(conversation_id):
    try:
        current_user_id = get_jwt_identity()
        current_user = User.query.get(current_user_id)
        if not current_user or current_user.role not in ['admin', 'agent']:
            return jsonify({'message': 'Unauthorized'}), 403
        data = request.get_json() or {}
        agent_id = data.get('agentId', current_user_id)
        convo = Conversation.query.get(conversation_id)
        if not convo:
            return jsonify({'message': 'Conversation not found'}), 404
        agent = User.query.get(agent_id)
        if not agent or agent.role != 'agent':
            return jsonify({'message': 'Invalid agent'}), 400
        convo.agent_id = agent_id
        db.session.commit()
        return jsonify(convo.to_dict()), 200
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@app.route('/api/conversations/<conversation_id>/messages', methods=['GET'])
@jwt_required()
def list_messages(conversation_id):
    try:
        current_user_id = get_jwt_identity()
        current_user = User.query.get(current_user_id)
        if not current_user:
            return jsonify({'message': 'Unauthorized'}), 403
        convo = Conversation.query.get(conversation_id)
        if not convo:
            return jsonify({'message': 'Conversation not found'}), 404
        # Simple visibility: admin sees all; agent if assigned; patient if owner
        if current_user.role == 'agent' and convo.agent_id not in [None, current_user_id]:
            return jsonify({'message': 'Unauthorized'}), 403
        if current_user.role not in ['admin', 'agent'] and convo.user_id != current_user_id:
            return jsonify({'message': 'Unauthorized'}), 403
        msgs = Message.query.filter_by(conversation_id=conversation_id).order_by(Message.created_at.asc()).all()
        return jsonify([m.to_dict() for m in msgs]), 200
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@app.route('/api/conversations/<conversation_id>/reply', methods=['POST'])
@jwt_required()
def reply_conversation(conversation_id):
    try:
        current_user_id = get_jwt_identity()
        current_user = User.query.get(current_user_id)
        if not current_user or current_user.role not in ['admin', 'agent']:
            return jsonify({'message': 'Unauthorized'}), 403
        data = request.get_json() or {}
        body = data.get('body')
        if not body:
            return jsonify({'message': 'Message body required'}), 400
        convo = Conversation.query.get(conversation_id)
        if not convo:
            return jsonify({'message': 'Conversation not found'}), 404
        # Send via Twilio to conversation's customer phone
        to_phone = convo.customer_phone
        if not to_phone:
            return jsonify({'message': 'Conversation has no customer phone'}), 400
        sent = send_sms_via_twilio(to_phone, body)
        if not sent:
            return jsonify({'message': 'Failed to send SMS'}), 500
        msg = Message(
            id=generate_id(),
            conversation_id=conversation_id,
            sender_type='agent',
            direction='outbound',
            body=body,
            from_number=os.environ.get('TWILIO_PHONE_NUMBER'),
            to_number=to_phone,
        )
        db.session.add(msg)
        convo.updated_at = datetime.utcnow()
        db.session.commit()
        return jsonify({'message': 'Sent', 'msg': msg.to_dict()}), 200
    except Exception as e:
        return jsonify({'message': str(e)}), 500

# ================== APPOINTMENTS ROUTES ==================

@app.route('/api/appointments', methods=['GET'])
@jwt_required()
def get_appointments():
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if user.role == 'patient':
            appointments = Appointment.query.filter_by(patient_id=user_id).all()
        elif user.role == 'doctor':
            appointments = Appointment.query.filter_by(doctor_id=user_id).all()
        else:  # admin
            appointments = Appointment.query.all()
        
        return jsonify([apt.to_dict() for apt in appointments]), 200
        
    except Exception as e:
        return jsonify({'message': str(e)}), 500

# Appointment availability for a doctor on a given date
@app.route('/api/appointments/availability', methods=['GET'])
@jwt_required()
def appointment_availability():
    try:
        doctor_id = request.args.get('doctorId')
        date_str = request.args.get('date')
        if not doctor_id or not date_str:
            return jsonify({'message': 'doctorId and date are required'}), 400

        try:
            day = datetime.fromisoformat(date_str).date()
        except Exception:
            return jsonify({'message': 'Invalid date format'}), 400

        appts = Appointment.query.filter_by(doctor_id=doctor_id).all()
        occupied = set()
        for a in appts:
            if a.date and a.time and a.status != 'cancelled':
                if isinstance(a.date, datetime):
                    d = a.date.date()
                else:
                    # a.date stored as date
                    d = a.date
                if d == day:
                    occupied.add(a.time)

        start_hour = 9
        end_hour = 17
        step = 30
        buffer_minutes = 10
        try:
            bm = request.args.get('bufferMinutes')
            if bm:
                buffer_minutes = max(0, int(bm))
        except Exception:
            pass
        slots = []
        t = datetime.combine(day, datetime.min.time()).replace(hour=start_hour, minute=0)
        end = datetime.combine(day, datetime.min.time()).replace(hour=end_hour, minute=0)
        occ_minutes = set()
        for hhmm in occupied:
            try:
                h, m = hhmm.split(':')
                occ_minutes.add(int(h) * 60 + int(m))
            except Exception:
                continue
        while t < end:
            hhmm = t.strftime('%H:%M')
            tm = t.hour * 60 + t.minute
            blocked = any(abs(tm - om) <= buffer_minutes for om in occ_minutes)
            slots.append({'time': hhmm, 'available': (hhmm not in occupied) and (not blocked)})
            t += timedelta(minutes=step)

        visit_type = request.args.get('type') or 'in_person'
        return jsonify({'doctorId': doctor_id, 'date': date_str, 'type': visit_type, 'slots': slots}), 200
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@app.route('/api/appointments/<appointment_id>', methods=['GET'])
@jwt_required()
def get_appointment(appointment_id):
    try:
        appointment = Appointment.query.get(appointment_id)
        
        if not appointment:
            return jsonify({'message': 'Appointment not found'}), 404
        
        return jsonify(appointment.to_dict()), 200
        
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@app.route('/api/appointments', methods=['POST'])
@jwt_required()
def create_appointment():
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        appointment = Appointment(
            id=generate_id(),
            patient_id=user_id if data.get('patientId') is None else data['patientId'],
            doctor_id=data['doctorId'],
            date=datetime.fromisoformat(data['date']).date(),
            time=data['time'],
            reason=data.get('reason', ''),
            status=data.get('status', 'scheduled'),
            visit_type=data.get('visitType', 'in_person')
        )
        
        db.session.add(appointment)
        db.session.commit()
        
        return jsonify(appointment.to_dict()), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500

@app.route('/api/appointments/<appointment_id>', methods=['PUT'])
@jwt_required()
def update_appointment(appointment_id):
    try:
        appointment = Appointment.query.get(appointment_id)
        
        if not appointment:
            return jsonify({'message': 'Appointment not found'}), 404
        
        data = request.get_json()
        
        if 'date' in data:
            appointment.date = datetime.fromisoformat(data['date']).date()
        if 'time' in data:
            appointment.time = data['time']
        if 'status' in data:
            appointment.status = data['status']
        if 'visitType' in data:
            appointment.visit_type = data['visitType']
        if 'reason' in data:
            appointment.reason = data['reason']
        if 'notes' in data:
            appointment.notes = data['notes']
        
        db.session.commit()
        
        return jsonify(appointment.to_dict()), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500

@app.route('/api/appointments/<appointment_id>', methods=['DELETE'])
@jwt_required()
def delete_appointment(appointment_id):
    try:
        appointment = Appointment.query.get(appointment_id)
        
        if not appointment:
            return jsonify({'message': 'Appointment not found'}), 404
        
        db.session.delete(appointment)
        db.session.commit()
        
        return jsonify({'message': 'Appointment deleted successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500

# ================== PRESCRIPTIONS ROUTES ==================

@app.route('/api/prescriptions', methods=['GET'])
@jwt_required()
def get_prescriptions():
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if user.role == 'patient':
            prescriptions = Prescription.query.filter_by(patient_id=user_id).all()
        elif user.role == 'doctor':
            prescriptions = Prescription.query.filter_by(doctor_id=user_id).all()
        else:  # admin
            prescriptions = Prescription.query.all()
        
        return jsonify([rx.to_dict() for rx in prescriptions]), 200
        
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@app.route('/api/prescriptions', methods=['POST'])
@jwt_required()
def create_prescription():
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        prescription = Prescription(
            id=generate_id(),
            patient_id=data['patientId'],
            doctor_id=user_id,
            medication=data['medication'],
            dosage=data['dosage'],
            frequency=data['frequency'],
            duration=data['duration'],
            notes=data.get('notes', '')
        )
        
        db.session.add(prescription)
        db.session.commit()
        
        return jsonify(prescription.to_dict()), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500

@app.route('/api/prescriptions/<prescription_id>', methods=['GET', 'PUT', 'DELETE'])
@jwt_required()
def manage_prescription(prescription_id):
    try:
        prescription = Prescription.query.get(prescription_id)
        
        if not prescription:
            return jsonify({'message': 'Prescription not found'}), 404
        
        if request.method == 'GET':
            return jsonify(prescription.to_dict()), 200
        
        elif request.method == 'PUT':
            data = request.get_json()
            
            if 'medication' in data:
                prescription.medication = data['medication']
            if 'dosage' in data:
                prescription.dosage = data['dosage']
            if 'frequency' in data:
                prescription.frequency = data['frequency']
            if 'duration' in data:
                prescription.duration = data['duration']
            if 'notes' in data:
                prescription.notes = data['notes']
            
            db.session.commit()
            return jsonify(prescription.to_dict()), 200
        
        elif request.method == 'DELETE':
            db.session.delete(prescription)
            db.session.commit()
            return jsonify({'message': 'Prescription deleted successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500

@app.route('/api/prescriptions/check-interactions', methods=['POST'])
@jwt_required()
def check_interactions():
    try:
        data = request.get_json() or {}
        meds = [m.lower() for m in (data.get('medications') or [])]
        allergies = [a.lower() for a in (data.get('allergies') or [])]
        warnings = []
        rules = [
            {'pair': ['ibuprofen', 'aspirin'], 'message': 'Ibuprofen + Aspirin may increase bleeding risk.'},
            {'pair': ['fluconazole', 'terbinafine'], 'message': 'Concurrent antifungal therapy may require monitoring.'},
        ]
        for r in rules:
            if all(x in meds for x in r['pair']):
                warnings.append(r['message'])
        for a in allergies:
            for m in meds:
                if a and m and a in m:
                    warnings.append(f'Allergy warning: {a} ~ {m}')
        return jsonify({'warnings': warnings}), 200
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@app.route('/api/prescriptions/<prescription_id>/refill', methods=['POST'])
@jwt_required()
def refill_prescription(prescription_id):
    try:
        rx = Prescription.query.get(prescription_id)
        if not rx:
            return jsonify({'message': 'Prescription not found'}), 404
        if rx.refills_remaining is None or rx.refills_remaining <= 0:
            return jsonify({'message': 'No refills remaining'}), 400
        rx.refills_remaining -= 1
        db.session.commit()
        return jsonify(rx.to_dict()), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500

@app.route('/api/appointments/<appointment_id>/notes/generate', methods=['POST'])
@jwt_required()
def generate_visit_summary(appointment_id):
    try:
        ap = Appointment.query.get(appointment_id)
        if not ap:
            return jsonify({'message': 'Appointment not found'}), 404
        summary = f"Visit Summary\nDoctor: {ap.doctor.name}\nPatient: {ap.patient.name}\nDate: {ap.date.isoformat()} {ap.time}\nReason: {ap.reason or '-'}\nStatus: {ap.status}\nType: {ap.visit_type}"
        ap.notes = summary
        db.session.commit()
        return jsonify(ap.to_dict()), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500

# ================== HEALTH RECORDS ROUTES ==================

@app.route('/api/health-records', methods=['GET'])
@jwt_required()
def get_health_records():
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if user.role == 'patient':
            records = HealthRecord.query.filter_by(patient_id=user_id).all()
        else:  # doctor or admin
            records = HealthRecord.query.all()
        
        return jsonify([record.to_dict() for record in records]), 200
        
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@app.route('/api/health-records', methods=['POST'])
@jwt_required()
def create_health_record():
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        record = HealthRecord(
            id=generate_id(),
            patient_id=data['patientId'],
            doctor_id=user_id,
            type=data['type'],
            description=data['description'],
            attachments=data.get('attachments', [])
        )
        
        db.session.add(record)
        db.session.commit()
        
        return jsonify(record.to_dict()), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500

@app.route('/api/health-records/<record_id>', methods=['GET', 'PUT', 'DELETE'])
@jwt_required()
def manage_health_record(record_id):
    try:
        record = HealthRecord.query.get(record_id)
        
        if not record:
            return jsonify({'message': 'Health record not found'}), 404
        
        if request.method == 'GET':
            return jsonify(record.to_dict()), 200
        
        elif request.method == 'PUT':
            data = request.get_json()
            
            if 'type' in data:
                record.type = data['type']
            if 'description' in data:
                record.description = data['description']
            if 'attachments' in data:
                record.attachments = data['attachments']
            
            db.session.commit()
            return jsonify(record.to_dict()), 200
        
        elif request.method == 'DELETE':
            db.session.delete(record)
            db.session.commit()
            return jsonify({'message': 'Health record deleted successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500

# ================== PHARMACY ROUTES ==================

@app.route('/api/pharmacy/products', methods=['GET'])
def get_pharmacy_products():
    try:
        products = PharmacyProduct.query.filter_by(in_stock=True).all()
        return jsonify([product.to_dict() for product in products]), 200
        
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@app.route('/api/pharmacy/products/<product_id>', methods=['GET'])
def get_pharmacy_product(product_id):
    try:
        product = PharmacyProduct.query.get(product_id)
        
        if not product:
            return jsonify({'message': 'Product not found'}), 404
        
        return jsonify(product.to_dict()), 200
        
    except Exception as e:
        return jsonify({'message': str(e)}), 500

# Admin: update pharmacy product
@app.route('/api/pharmacy/products/<product_id>', methods=['PUT'])
@jwt_required()
def update_pharmacy_product(product_id):
    try:
        current_user_id = get_jwt_identity()
        current_user = User.query.get(current_user_id)

        if current_user.role != 'admin':
            return jsonify({'message': 'Unauthorized'}), 403

        product = PharmacyProduct.query.get(product_id)
        if not product:
            return jsonify({'message': 'Product not found'}), 404

        data = request.get_json()
        if 'price' in data:
            product.price = float(data['price'])
        if 'inStock' in data:
            product.in_stock = bool(data['inStock'])
        if 'description' in data:
            product.description = data['description']
        if 'category' in data:
            product.category = data['category']
        if 'prescriptionRequired' in data:
            product.prescription_required = bool(data['prescriptionRequired'])

        db.session.commit()
        return jsonify(product.to_dict()), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500

@app.route('/api/pharmacy/orders', methods=['POST'])
@jwt_required()
def create_order():
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        order = Order(
            id=generate_id(),
            user_id=user_id,
            total=data['total'],
            shipping_address=data['shippingAddress'],
            status='pending'
        )
        
        db.session.add(order)
        
        # Create order items
        for item_data in data['items']:
            item = OrderItem(
                id=generate_id(),
                order_id=order.id,
                product_id=item_data['productId'],
                quantity=item_data['quantity'],
                price=item_data['price']
            )
            db.session.add(item)
        
        db.session.commit()
        
        return jsonify(order.to_dict()), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500

@app.route('/api/pharmacy/orders', methods=['GET'])
@jwt_required()
def get_orders():
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if user.role == 'admin':
            orders = Order.query.all()
        else:
            orders = Order.query.filter_by(user_id=user_id).all()
        
        return jsonify([order.to_dict() for order in orders]), 200
        
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@app.route('/api/pharmacy/orders/<order_id>', methods=['GET'])
@jwt_required()
def get_order_by_id(order_id):
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        order = Order.query.get(order_id)
        if not order:
            return jsonify({'message': 'Order not found'}), 404
        if user.role != 'admin' and order.user_id != user_id:
            return jsonify({'message': 'Order not found'}), 404
        return jsonify(order.to_dict()), 200
    except Exception as e:
        return jsonify({'message': str(e)}), 500

# Admin: update order status
@app.route('/api/pharmacy/orders/<order_id>', methods=['PUT'])
@jwt_required()
def update_order(order_id):
    try:
        current_user_id = get_jwt_identity()
        current_user = User.query.get(current_user_id)

        if current_user.role != 'admin':
            return jsonify({'message': 'Unauthorized'}), 403

        order = Order.query.get(order_id)
        if not order:
            return jsonify({'message': 'Order not found'}), 404

        data = request.get_json()
        if 'status' in data:
            order.status = data['status']
        db.session.commit()
        return jsonify(order.to_dict()), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500

# ================== DOCTORS ROUTES ==================

@app.route('/api/doctors', methods=['GET'])
def get_doctors():
    try:
        doctors = User.query.filter_by(role='doctor').all()
        return jsonify([doctor.to_dict() for doctor in doctors]), 200
        
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@app.route('/api/doctors/<doctor_id>', methods=['GET'])
def get_doctor(doctor_id):
    try:
        doctor = User.query.filter_by(id=doctor_id, role='doctor').first()
        
        if not doctor:
            return jsonify({'message': 'Doctor not found'}), 404
        
        return jsonify(doctor.to_dict()), 200
        
    except Exception as e:
        return jsonify({'message': str(e)}), 500

# ================== ADMIN ROUTES ==================

@app.route('/api/admin/stats', methods=['GET'])
@jwt_required()
def get_admin_stats():
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if user.role != 'admin':
            return jsonify({'message': 'Unauthorized'}), 403
        
        stats = {
            'totalUsers': User.query.count(),
            'totalPatients': User.query.filter_by(role='patient').count(),
            'totalDoctors': User.query.filter_by(role='doctor').count(),
            'totalAppointments': Appointment.query.count(),
            'todayAppointments': Appointment.query.filter_by(date=datetime.utcnow().date()).count(),
            'totalPrescriptions': Prescription.query.count(),
            'totalOrders': Order.query.count()
        }
        
        return jsonify(stats), 200
        
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@app.route('/api/admin/users', methods=['GET'])
@jwt_required()
def get_all_users():
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if user.role != 'admin':
            return jsonify({'message': 'Unauthorized'}), 403
        
        users = User.query.all()
        return jsonify([u.to_dict() for u in users]), 200
        
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@app.route('/api/admin/users/<user_id>', methods=['PUT'])
@jwt_required()
def update_user(user_id):
    try:
        current_user_id = get_jwt_identity()
        current_user = User.query.get(current_user_id)
        
        if current_user.role != 'admin':
            return jsonify({'message': 'Unauthorized'}), 403
        
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'message': 'User not found'}), 404
        
        data = request.get_json()
        
        if 'name' in data:
            user.name = data['name']
        if 'email' in data:
            user.email = data['email']
        if 'phone' in data:
            user.phone = data['phone']
        if 'role' in data:
            user.role = data['role']
        
        db.session.commit()
        
        return jsonify(user.to_dict()), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500

@app.route('/api/admin/users/<user_id>', methods=['DELETE'])
@jwt_required()
def delete_user(user_id):
    try:
        current_user_id = get_jwt_identity()
        current_user = User.query.get(current_user_id)
        
        if current_user.role != 'admin':
            return jsonify({'message': 'Unauthorized'}), 403
        
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'message': 'User not found'}), 404
        
        db.session.delete(user)
        db.session.commit()
        
        return jsonify({'message': 'User deleted successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500

# ================== SEED DATA (Optional) ==================

def seed_data():
    """Run this once to populate the database with sample data"""
    # Create admin user (idempotent)
    existing_admin = User.query.filter_by(email='admin@healthcare.com').first()
    if not existing_admin:
        admin = User(
            id=generate_id(),
            email='admin@healthcare.com',
            password_hash=hash_password('admin123'),
            name='Admin User',
            role='admin'
        )
        db.session.add(admin)
    
    # Create sample doctors (idempotent per email)
    doctors_data = [
        {'name': 'Dr. Sarah Johnson', 'email': 'sarah.johnson@healthcare.com', 'specialization': 'Cardiology', 'license': 'MD123456'},
        {'name': 'Dr. Michael Chen', 'email': 'michael.chen@healthcare.com', 'specialization': 'Pediatrics', 'license': 'MD234567'},
        {'name': 'Dr. Emily Brown', 'email': 'emily.brown@healthcare.com', 'specialization': 'Dermatology', 'license': 'MD345678'},
    ]
    
    doctors = []
    for doc_data in doctors_data:
        existing_doctor = User.query.filter_by(email=doc_data['email']).first()
        if not existing_doctor:
            doctor = User(
                id=generate_id(),
                email=doc_data['email'],
                password_hash=hash_password('doctor123'),
                name=doc_data['name'],
                role='doctor',
                specialization=doc_data['specialization'],
                license=doc_data['license']
            )
            db.session.add(doctor)
            doctors.append(doctor)
    
    # Create sample patient (idempotent)
    existing_patient = User.query.filter_by(email='patient@example.com').first()
    if not existing_patient:
        patient = User(
            id=generate_id(),
            email='patient@example.com',
            password_hash=hash_password('patient123'),
            name='John Doe',
            role='patient',
            phone='555-0123'
        )
        db.session.add(patient)
    
    # Create sample pharmacy products
    products_data = [
        # Pain Relief / OTC
        {'name': 'Aspirin 100mg', 'description': 'Pain reliever and fever reducer', 'price': 9.99, 'category': 'Pain Relief', 'prescription_required': False},
        {'name': 'Ibuprofen 200mg', 'description': 'Nonsteroidal anti-inflammatory', 'price': 7.49, 'category': 'Pain Relief', 'prescription_required': False},
        {'name': 'Acetaminophen 500mg', 'description': 'Pain reliever and fever reducer', 'price': 6.99, 'category': 'Pain Relief', 'prescription_required': False},
        {'name': 'Naproxen 220mg', 'description': 'NSAID for pain relief', 'price': 8.99, 'category': 'Pain Relief', 'prescription_required': False},
        {'name': 'Diclofenac Gel 1%', 'description': 'Topical pain relief gel', 'price': 12.99, 'category': 'Pain Relief', 'prescription_required': False},

        # Cold & Flu / OTC
        {'name': 'Cold & Flu Relief Syrup', 'description': 'Multi-symptom cold relief', 'price': 11.99, 'category': 'Cold & Flu', 'prescription_required': False},
        {'name': 'Cough Suppressant Lozenges', 'description': 'Menthol-based cough lozenges', 'price': 4.99, 'category': 'Cold & Flu', 'prescription_required': False},
        {'name': 'Decongestant Nasal Spray', 'description': 'Fast relief for nasal congestion', 'price': 8.49, 'category': 'Cold & Flu', 'prescription_required': False},
        {'name': 'Antihistamine Tablets', 'description': 'Relief for allergy symptoms', 'price': 5.99, 'category': 'Allergy', 'prescription_required': False},
        {'name': 'Loratadine 10mg', 'description': 'Non-drowsy allergy relief', 'price': 9.49, 'category': 'Allergy', 'prescription_required': False},

        # Antibiotics / RX
        {'name': 'Amoxicillin 500mg', 'description': 'Broad-spectrum antibiotic', 'price': 24.99, 'category': 'Antibiotics', 'prescription_required': True},
        {'name': 'Azithromycin 250mg', 'description': 'Macrolide antibiotic', 'price': 29.99, 'category': 'Antibiotics', 'prescription_required': True},
        {'name': 'Ciprofloxacin 500mg', 'description': 'Fluoroquinolone antibiotic', 'price': 34.99, 'category': 'Antibiotics', 'prescription_required': True},
        {'name': 'Doxycycline 100mg', 'description': 'Tetracycline antibiotic', 'price': 22.99, 'category': 'Antibiotics', 'prescription_required': True},
        {'name': 'Cephalexin 500mg', 'description': 'Cephalosporin antibiotic', 'price': 19.99, 'category': 'Antibiotics', 'prescription_required': True},

        # Cardiovascular / RX
        {'name': 'Lisinopril 10mg', 'description': 'ACE inhibitor for blood pressure', 'price': 19.99, 'category': 'Cardiovascular', 'prescription_required': True},
        {'name': 'Amlodipine 5mg', 'description': 'Calcium channel blocker', 'price': 21.99, 'category': 'Cardiovascular', 'prescription_required': True},
        {'name': 'Metoprolol 50mg', 'description': 'Beta-blocker for hypertension', 'price': 23.99, 'category': 'Cardiovascular', 'prescription_required': True},
        {'name': 'Atorvastatin 20mg', 'description': 'Statin for cholesterol', 'price': 26.49, 'category': 'Cardiovascular', 'prescription_required': True},
        {'name': 'Losartan 50mg', 'description': 'ARB for blood pressure', 'price': 18.99, 'category': 'Cardiovascular', 'prescription_required': True},

        # Diabetes / RX
        {'name': 'Metformin 500mg', 'description': 'First-line therapy for type 2 diabetes', 'price': 15.99, 'category': 'Diabetes', 'prescription_required': True},
        {'name': 'Insulin Glargine', 'description': 'Long-acting insulin', 'price': 49.99, 'category': 'Diabetes', 'prescription_required': True},
        {'name': 'Gliclazide 80mg', 'description': 'Sulfonylurea for diabetes', 'price': 17.99, 'category': 'Diabetes', 'prescription_required': True},
        {'name': 'Dapagliflozin 10mg', 'description': 'SGLT2 inhibitor', 'price': 39.99, 'category': 'Diabetes', 'prescription_required': True},
        {'name': 'Sitagliptin 100mg', 'description': 'DPP-4 inhibitor', 'price': 44.99, 'category': 'Diabetes', 'prescription_required': True},

        # Gastrointestinal
        {'name': 'Omeprazole 20mg', 'description': 'Proton pump inhibitor', 'price': 13.99, 'category': 'Gastrointestinal', 'prescription_required': False},
        {'name': 'Pantoprazole 40mg', 'description': 'Proton pump inhibitor', 'price': 16.99, 'category': 'Gastrointestinal', 'prescription_required': True},
        {'name': 'Antacid Chewable Tablets', 'description': 'Neutralizes stomach acid', 'price': 6.49, 'category': 'Gastrointestinal', 'prescription_required': False},
        {'name': 'Loperamide 2mg', 'description': 'Anti-diarrheal', 'price': 5.49, 'category': 'Gastrointestinal', 'prescription_required': False},
        {'name': 'Probiotic Capsules', 'description': 'Gut health support', 'price': 12.49, 'category': 'Gastrointestinal', 'prescription_required': False},

        # Dermatology
        {'name': 'Hydrocortisone Cream 1%', 'description': 'Anti-itch cream', 'price': 7.99, 'category': 'Dermatology', 'prescription_required': False},
        {'name': 'Clotrimazole Cream 1%', 'description': 'Antifungal cream', 'price': 6.99, 'category': 'Dermatology', 'prescription_required': False},
        {'name': 'Mupirocin Ointment', 'description': 'Topical antibiotic (RX)', 'price': 14.99, 'category': 'Dermatology', 'prescription_required': True},
        {'name': 'Benzoyl Peroxide Gel 5%', 'description': 'Acne treatment', 'price': 9.99, 'category': 'Dermatology', 'prescription_required': False},
        {'name': 'Calamine Lotion', 'description': 'Skin soothing lotion', 'price': 5.99, 'category': 'Dermatology', 'prescription_required': False},

        # Eye Care
        {'name': 'Artificial Tears', 'description': 'Lubricating eye drops', 'price': 7.49, 'category': 'Eye Care', 'prescription_required': False},
        {'name': 'Antibiotic Eye Drops', 'description': 'Ofloxacin eye drops (RX)', 'price': 18.99, 'category': 'Eye Care', 'prescription_required': True},
        {'name': 'Antihistamine Eye Drops', 'description': 'Relief for itchy eyes', 'price': 9.49, 'category': 'Eye Care', 'prescription_required': False},
        {'name': 'Dry Eye Gel', 'description': 'Long-lasting lubrication', 'price': 10.99, 'category': 'Eye Care', 'prescription_required': False},
        {'name': 'Contact Lens Solution', 'description': 'Cleaning and storage', 'price': 12.99, 'category': 'Eye Care', 'prescription_required': False},

        # Vitamins & Supplements
        {'name': 'Vitamin D3', 'description': 'Vitamin supplement', 'price': 14.99, 'category': 'Vitamins', 'prescription_required': False},
        {'name': 'Vitamin C 1000mg', 'description': 'Immune support', 'price': 9.99, 'category': 'Vitamins', 'prescription_required': False},
        {'name': 'Vitamin B12', 'description': 'Energy support', 'price': 8.49, 'category': 'Vitamins', 'prescription_required': False},
        {'name': 'Multivitamin Tablets', 'description': 'Daily multivitamin', 'price': 12.99, 'category': 'Vitamins', 'prescription_required': False},
        {'name': 'Fish Oil 1000mg', 'description': 'Omega-3 supplement', 'price': 15.99, 'category': 'Supplements', 'prescription_required': False},

        # Antifungal / Antiviral
        {'name': 'Fluconazole 150mg', 'description': 'Systemic antifungal (RX)', 'price': 19.99, 'category': 'Antifungal', 'prescription_required': True},
        {'name': 'Terbinafine 250mg', 'description': 'Antifungal (RX)', 'price': 21.99, 'category': 'Antifungal', 'prescription_required': True},
        {'name': 'Oseltamivir 75mg', 'description': 'Antiviral (RX)', 'price': 34.99, 'category': 'Antiviral', 'prescription_required': True},
        {'name': 'Topical Antifungal Powder', 'description': 'OTC antifungal powder', 'price': 6.99, 'category': 'Antifungal', 'prescription_required': False},
        {'name': 'Herbal Immune Support', 'description': 'Herbal supplement', 'price': 9.49, 'category': 'Supplements', 'prescription_required': False},

        # ENT & Respiratory
        {'name': 'Saline Nasal Spray', 'description': 'Moisturizes dry nasal passages', 'price': 5.99, 'category': 'ENT', 'prescription_required': False},
        {'name': 'Montelukast 10mg', 'description': 'Leukotriene receptor antagonist (RX)', 'price': 24.99, 'category': 'Respiratory', 'prescription_required': True},
        {'name': 'Inhaled Bronchodilator', 'description': 'Short-acting inhaler (RX)', 'price': 39.99, 'category': 'Respiratory', 'prescription_required': True},
        {'name': 'Steam Inhaler Capsules', 'description': 'Soothing inhalation capsules', 'price': 4.99, 'category': 'Respiratory', 'prescription_required': False},
        {'name': 'Throat Spray', 'description': 'Relieves sore throat', 'price': 6.49, 'category': 'ENT', 'prescription_required': False},

        # First Aid & Wellness
        {'name': 'Antiseptic Solution', 'description': 'Wound cleansing', 'price': 5.49, 'category': 'First Aid', 'prescription_required': False},
        {'name': 'Bandage Roll', 'description': 'Elastic bandage', 'price': 3.99, 'category': 'First Aid', 'prescription_required': False},
        {'name': 'Digital Thermometer', 'description': 'Body temperature monitoring', 'price': 14.49, 'category': 'Wellness Devices', 'prescription_required': False},
        {'name': 'Blood Pressure Monitor', 'description': 'Home BP monitoring device', 'price': 49.99, 'category': 'Wellness Devices', 'prescription_required': False},
        {'name': 'Glucometer Kit', 'description': 'Blood glucose testing kit', 'price': 29.99, 'category': 'Wellness Devices', 'prescription_required': False},
    ]
    
    for prod_data in products_data:
        # Treat product name as a natural key for idempotency
        existing_product = PharmacyProduct.query.filter_by(name=prod_data['name']).first()
        if not existing_product:
            product = PharmacyProduct(
                id=generate_id(),
                name=prod_data['name'],
                description=prod_data['description'],
                price=prod_data['price'],
                category=prod_data['category'],
                in_stock=True,
                prescription_required=prod_data['prescription_required']
            )
            db.session.add(product)
    
    db.session.commit()
    print("Sample data seeded successfully (idempotent run).")

# ================== MAIN ==================

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        # Ensure new columns exist for existing databases
        try:
            # Add column if it does not exist (PostgreSQL 9.6+ supports IF NOT EXISTS)
            with db.engine.begin() as conn:
                conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS image_url VARCHAR(500);"))
                conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS phone_verified BOOLEAN DEFAULT FALSE;"))
                conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS phone_otp_hash TEXT;"))
                conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS phone_otp_expires TIMESTAMP;"))
                conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS phone_otp_attempts INTEGER DEFAULT 0;"))
                conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS phone_otp_last_sent TIMESTAMP;"))
                conn.execute(text("ALTER TABLE appointments ADD COLUMN IF NOT EXISTS visit_type VARCHAR(20) DEFAULT 'in_person';"))
                conn.execute(text("ALTER TABLE prescriptions ADD COLUMN IF NOT EXISTS refills_remaining INTEGER DEFAULT 0;"))
                conn.execute(text("ALTER TABLE prescriptions ADD COLUMN IF NOT EXISTS interactions JSON;"))
        except Exception as e:
            print(f"Failed to add users.image_url column: {e}")
            raise
        print("Database tables created!")
        
        # Uncomment the line below to seed sample data (run only once)
        seed_data()
    
    app.run(debug=True, port=5000)