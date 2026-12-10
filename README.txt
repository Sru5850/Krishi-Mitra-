KRISHI MITRA - UPDATED STUDENT PROJECT
======================================

WHAT IS INCLUDED
- Responsive Flask website with mobile-friendly layout
- Leaf image upload, file-content validation and preview
- Experimental plant-leaf classifier integration using the model author's published
  EfficientNet-B2 + attention architecture and checkpoint loader
- Farmer guidance and general farm-product information
- Searchable directory of administrator-approved agricultural outlets
- Farmer enquiry form (stored in SQLite; it does not send SMS/email/WhatsApp)
- Farmer, Outlet Owner and Admin accounts with separate dashboards
- Outlet owner submissions start as pending; Admin can approve/reject them
- Health endpoint: /health

RUN ON WINDOWS (VS CODE)
1. Extract this ZIP and open the folder that directly contains app.py.
2. Open Terminal > New Terminal.
3. Create an environment: py -m venv .venv
4. Activate it: .venv\Scripts\Activate.ps1
5. Install packages: py -m pip install -r requirements.txt
6. Start: py app.py
7. Open: http://127.0.0.1:5000

AI MODEL
- Default model repository: Abuzaid01/plant-disease-classifier
- Default checkpoint filename: model.pth
- First prediction requires internet access to download the checkpoint from Hugging Face.
- The model is loaded once per running process and cached in memory.
- The model has a limited set of PlantVillage-style classes. Use the class_names stored
  in the checkpoint as the source of truth; do not assume it supports every crop.
- Top scores are raw model scores, not calibrated probabilities.
- It can be wrong on real farm photographs, unsupported crops, mixed symptoms, poor
  lighting or backgrounds. It is an educational demonstration, not a diagnosis.
- Confirm suspected disease with a qualified agriculture officer before taking
  crop-protection action.

IF AI LOADING FAILS
1. Confirm internet access on the first run.
2. Activate .venv and run: py -m pip install -r requirements.txt
3. Restart Flask: Ctrl+C, then py app.py
4. Read the full traceback in the VS Code terminal. The browser displays a short
   friendly error; the terminal contains the technical details.
5. Confirm that Hugging Face model access is available and that the checkpoint file
   configured by PLANT_DISEASE_MODEL_FILE exists in the repository.

ACCOUNTS AND ADMIN
- Farmer and Outlet Owner accounts can register at /register.
- Passwords are hashed before storage; the app does not store plain-text passwords.
- Public Admin signup is disabled. Set ADMIN_EMAIL and ADMIN_PASSWORD before the
  first app start to create the Admin account. Keep these credentials private.
- Set a long random SECRET_KEY in the environment before deployment. The development
  fallback key is not suitable for a public website.
- Password-protected Admin access is intentional; a public password-free Admin role
  would allow anyone to approve outlet listings and view account details.

DATA AND DEPLOYMENT LIMITATIONS
- New installations do not seed fake/sample shops. The public outlet directory is
  empty until genuine outlet owners register and an Admin approves their listings.
- SQLite and uploaded photos are stored on the local filesystem. Many free cloud hosts
  use ephemeral storage; data/photos can disappear after a restart or redeploy.
- The PyTorch model increases deployment size, memory use and cold-start time. Test
  locally first; confirm the hosting plan has enough memory and persistent storage.
- This is a student prototype, not a production-ready agricultural or commerce service.
- There is no payment processing, live inventory, order fulfilment, SMS/email sending,
  or verified agricultural advisory service.

RENDER (ONLY AFTER LOCAL TESTING)
- Build command: pip install -r requirements.txt
- Start command: gunicorn app:app
- Configure SECRET_KEY, ADMIN_EMAIL and ADMIN_PASSWORD in Render environment variables.
- Add persistent storage / managed database before relying on stored records or uploads.

ACCOUNT LOGIN UPDATE
New registrations use a mobile number and password. Mobile numbers must be unique. Email is optional for new registrations. Existing accounts created before this update have no mobile number saved; they must be re-registered in a fresh demo database or have a phone number added by the project administrator before mobile login will work.
