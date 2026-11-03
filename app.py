from flask import Flask, render_template, request, jsonify
from pathlib import Path
import sqlite3, os, datetime, random

app = Flask(__name__)
DB = Path(os.environ.get('MEDQUEUE_DB', Path(__file__).with_name('medqueue.db')))
CLINICS = ['Астана қалалық №1 емхана','Астана қалалық №4 емхана','MedLine медициналық орталығы']
DOCTORS = [
 {'id':1,'name':'Айдана Ермекқызы','role':'Терапевт','clinic':CLINICS[0],'initials':'АЕ','color':'mint','experience':'8 жыл','time':'09:00–17:00'},
 {'id':2,'name':'Данияр Нұрланұлы','role':'Кардиолог','clinic':CLINICS[1],'initials':'ДН','color':'blue','experience':'12 жыл','time':'10:00–18:00'},
 {'id':3,'name':'Аружан Бақытқызы','role':'Педиатр','clinic':CLINICS[0],'initials':'АБ','color':'peach','experience':'6 жыл','time':'08:00–16:00'},
 {'id':4,'name':'Мәдина Асқарқызы','role':'Невропатолог','clinic':CLINICS[2],'initials':'МА','color':'lavender','experience':'10 жыл','time':'09:00–17:00'},
 {'id':5,'name':'Ерасыл Қайратұлы','role':'Офтальмолог','clinic':CLINICS[1],'initials':'ЕҚ','color':'blue','experience':'7 жыл','time':'11:00–19:00'},
 {'id':6,'name':'Жанар Серікқызы','role':'Дерматолог','clinic':CLINICS[2],'initials':'ЖС','color':'mint','experience':'9 жыл','time':'09:00–16:00'}]

def connect():
 c=sqlite3.connect(DB);c.row_factory=sqlite3.Row;return c

def init_db():
 with connect() as c:
  c.execute('CREATE TABLE IF NOT EXISTS appointments (id INTEGER PRIMARY KEY AUTOINCREMENT, patient TEXT NOT NULL, phone TEXT NOT NULL, doctor_id INTEGER NOT NULL, clinic TEXT NOT NULL, visit_date TEXT NOT NULL, visit_time TEXT NOT NULL, ticket TEXT UNIQUE NOT NULL, status TEXT NOT NULL DEFAULT "Күтілуде", created_at TEXT NOT NULL)')

@app.route('/')
def home(): return render_template('index.html',doctors=DOCTORS,clinics=CLINICS)

@app.route('/api/appointments',methods=['GET','POST'])
def appointments():
 if request.method=='GET':
  phone=request.args.get('phone','').strip()
  with connect() as c:
   rows=c.execute('SELECT * FROM appointments WHERE phone=? ORDER BY id DESC',(phone,)).fetchall() if phone else []
  return jsonify([dict(r) | {'doctor':next((d['name'] for d in DOCTORS if d['id']==r['doctor_id']),'Дәрігер')} for r in rows])
 data=request.get_json(silent=True) or {}
 try:
  patient=str(data.get('patient','')).strip();phone=str(data.get('phone','')).strip();doctor_id=int(data.get('doctor_id',0));date=str(data.get('date',''));time=str(data.get('time',''))
  doctor=next((d for d in DOCTORS if d['id']==doctor_id),None)
  if not doctor or len(patient)<3 or len(phone)<9 or not date or not time: return jsonify(error='Барлық өрісті дұрыс толтырыңыз.'),400
  visit=datetime.date.fromisoformat(date)
  if visit<datetime.date.today(): return jsonify(error='Өткен күнге жазылуға болмайды.'),400
  if time not in ['09:00','10:00','11:00','12:00','14:00','15:00','16:00']:return jsonify(error='Уақыт дұрыс емес.'),400
  with connect() as c:
   exists=c.execute('SELECT id FROM appointments WHERE doctor_id=? AND visit_date=? AND visit_time=? AND status != "Бас тартылды"',(doctor_id,date,time)).fetchone()
   if exists:return jsonify(error='Бұл уақыт бос емес. Басқа уақытты таңдаңыз.'),409
   ticket='MQ-'+datetime.datetime.now().strftime('%m%d')+'-'+str(random.randint(1000,9999))
   while c.execute('SELECT id FROM appointments WHERE ticket=?',(ticket,)).fetchone():ticket='MQ-'+str(random.randint(100000,999999))
   c.execute('INSERT INTO appointments (patient,phone,doctor_id,clinic,visit_date,visit_time,ticket,created_at) VALUES (?,?,?,?,?,?,?,?)',(patient,phone,doctor_id,doctor['clinic'],date,time,ticket,datetime.datetime.now().isoformat()))
  return jsonify(ok=True,ticket=ticket,doctor=doctor['name'],clinic=doctor['clinic'],date=date,time=time),201
 except (ValueError,TypeError):return jsonify(error='Деректер форматы дұрыс емес.'),400

@app.route('/api/appointments/<ticket>/cancel',methods=['POST'])
def cancel(ticket):
 phone=str((request.get_json(silent=True) or {}).get('phone','')).strip()
 with connect() as c:
  result=c.execute('UPDATE appointments SET status="Бас тартылды" WHERE ticket=? AND phone=? AND status="Күтілуде"',(ticket,phone))
  if not result.rowcount:return jsonify(error='Жазылу табылмады немесе өзгертілген.'),404
 return jsonify(ok=True)

@app.route('/api/admin')
def admin():
 key=os.environ.get('MEDQUEUE_ADMIN_KEY')
 if not key or request.headers.get('X-Admin-Key')!=key:return jsonify(error='Рұқсат жоқ. MEDQUEUE_ADMIN_KEY орнатыңыз.'),403
 with connect() as c:rows=c.execute('SELECT * FROM appointments ORDER BY id DESC LIMIT 100').fetchall()
 return jsonify([dict(r) for r in rows])

init_db()
if __name__=='__main__':app.run(debug=os.environ.get('FLASK_DEBUG')=='1',host='0.0.0.0',port=int(os.environ.get('PORT','5000')))
