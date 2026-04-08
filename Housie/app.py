import os
import random
import uuid
import urllib.parse
from flask import Flask, render_template, request, redirect, url_for, session, jsonify

app = Flask(__name__)
# ఆన్‌లైన్‌లో పెట్టినప్పుడు సెక్యూరిటీ కోసం Secret Key
app.secret_key = os.environ.get("SECRET_KEY", "housie_pro_no_ai_123")

# Game Database
game_state = {
    "called_numbers": [], 
    "users": {}, 
    "winners": {
        "jaldhi": [], 
        "top": [],
        "middle": [],
        "bottom": [],
        "full": []
    },
    "voice_room_id": "tambola-live-" + str(uuid.uuid4())[:6] # ఆడియో కోసం యూనిక్ ID
}

# 90 నంబర్లను సర్దే లాజిక్
def generate_proper_tickets(count):
    all_nums = list(range(1, 91))
    random.shuffle(all_nums)
    final_tickets = []
    for i in range(count):
        t_nums = sorted(all_nums[i*15 : (i+1)*15])
        ticket = [[0 for _ in range(9)] for _ in range(3)]
        for idx, n in enumerate(t_nums):
            row = idx % 3
            col = (n-1) // 10
            if col > 8: col = 8
            while ticket[row][col] != 0:
                col = (col + 1) % 9
            ticket[row][col] = n
        final_tickets.append(ticket)
    return final_tickets

# --- ఆటోమేటిక్ విన్నర్ చెకర్ ---
def auto_check_winners():
    called = set(game_state["called_numbers"])
    for token, data in game_state["users"].items():
        phone = data.get("phone", "User")
        for ticket in data["tickets"]:
            t_nums = [num for row in ticket for num in row if num != 0]
            
            # Jaldhi 5
            matched = [n for n in t_nums if n in called]
            if len(matched) >= 5 and phone not in game_state["winners"]["jaldhi"]:
                if len(game_state["winners"]["jaldhi"]) < 3:
                    game_state["winners"]["jaldhi"].append(phone)

            # Rows (Top, Middle, Bottom)
            rows_map = ["top", "middle", "bottom"]
            for i in range(3):
                row_nums = [n for n in ticket[i] if n != 0]
                if row_nums and all(n in called for n in row_nums):
                    if phone not in game_state["winners"][rows_map[i]]:
                        if len(game_state["winners"][rows_map[i]]) < 3:
                            game_state["winners"][rows_map[i]].append(phone)

            # Full Housie
            if t_nums and all(n in called for n in t_nums):
                if phone not in game_state["winners"]["full"]:
                    if len(game_state["winners"]["full"]) < 3:
                        game_state["winners"]["full"].append(phone)

@app.route('/')
def home():
    return render_template('admin_login.html')

@app.route('/login', methods=['POST'])
def login():
    if request.form.get('username') == "admin" and request.form.get('password') == "admin123":
        session['admin'] = True
        return redirect(url_for('dashboard'))
    return "Invalid Credentials"

@app.route('/dashboard')
def dashboard():
    if not session.get('admin'): return redirect(url_for('home'))
    # Admin కి Voice ID ని పంపిస్తున్నాము
    return render_template('admin_dashboard.html', voice_id=game_state["voice_room_id"])

@app.route('/generate_link', methods=['POST'])
def generate_link():
    phone = request.form.get('phone')
    count = int(request.form.get('ticket_count', 1))
    token = str(uuid.uuid4())[:8]
    # Phone number ని కూడా స్టోర్ చేస్తున్నాము విన్నర్ ట్రాకింగ్ కోసం
    game_state["users"][token] = {"tickets": generate_proper_tickets(count), "phone": phone}
    
    link = f"{request.host_url}ticket/{token}"
    msg = f"మీ తంబోలా టిక్కెట్లు ఇక్కడ ఉన్నాయి: {link}\nలైవ్ వాయిస్ వినడానికి లింక్ ఓపెన్ చేసి Join Audio నొక్కండి."
    whatsapp_url = f"https://api.whatsapp.com/send?phone={phone}&text={urllib.parse.quote(msg)}"
    return jsonify({"whatsapp_url": whatsapp_url})

@app.route('/call_number', methods=['POST'])
def call_number():
    available = [n for n in range(1, 91) if n not in game_state["called_numbers"]]
    if not available: return jsonify({"status": "over"})
    num = random.choice(available)
    game_state["called_numbers"].append(num)
    
    # ప్రతి నంబర్ కాల్ చేసినప్పుడు విన్నర్లను చెక్ చేస్తుంది
    auto_check_winners()
    return jsonify({"number": num, "history": game_state["called_numbers"]})

@app.route('/restart_game', methods=['POST'])
def restart_game():
    game_state["called_numbers"] = []
    game_state["users"] = {}
    game_state["winners"] = {k: [] for k in game_state["winners"]}
    game_state["voice_room_id"] = "tambola-live-" + str(uuid.uuid4())[:6] # కొత్త రూమ్ ID
    return jsonify({"status": "restarted"})

@app.route('/get_updates')
def get_updates():
    # నంబర్లు మరియు విన్నర్ల లిస్ట్ రెండింటినీ పంపిస్తుంది
    return jsonify({
        "called": game_state["called_numbers"],
        "winners": game_state["winners"]
    })

@app.route('/ticket/<token>')
def show_ticket(token):
    user_data = game_state["users"].get(token)
    if not user_data: return "<h1>Ticket Not Found!</h1>"
    # యూజర్ కి కూడా Voice ID ని పంపిస్తున్నాము
    return render_template('user_ticket.html', 
                           tickets=user_data['tickets'], 
                           voice_id=game_state["voice_room_id"])

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)