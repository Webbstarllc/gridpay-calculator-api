# GridPay Quick Start Checklist
**Get GridPay running in 15 minutes**

---

## ✅ **Pre-Flight Checklist**

### **What You Need:**
- [ ] Smart Meter Texas interval data (CSV file)
- [ ] Tesla Developer account (developer.tesla.com)
- [ ] Replit account (free tier works)
- [ ] PostgreSQL database (Replit provides this)
- [ ] Google Gemini API key (optional, for AI features)

---

## 🚀 **15-Minute Deployment**

### **Step 1: Create Replit Project (2 minutes)**
1. Go to replit.com
2. Click "Create Repl"
3. Select "Python" template
4. Name it: `gridpay-production`
5. Click "Create Repl"

✅ **Checkpoint:** You should see a blank Python environment

### **Step 2: Upload Core Files (3 minutes)**
Upload these files from the package:
- [ ] `texas_energy_calculator_v2.py`
- [ ] `texas_plan_comparison.py`
- [ ] `texas_bill_audit.py`
- [ ] `tesla_oauth_fix.py`
- [ ] `database.py`
- [ ] `main.py` (from REPLIT_DEPLOYMENT.md)

✅ **Checkpoint:** All 6 files visible in Replit file browser

### **Step 3: Configure Environment (3 minutes)**
Click "Secrets" (🔒 icon) in Replit sidebar and add:

```bash
# Required:
TESLA_CLIENT_ID=your_client_id_here
TESLA_CLIENT_SECRET=your_client_secret_here
TESLA_REDIRECT_URI=https://gridpay-production.your-username.repl.co/auth/tesla/callback
FLASK_SECRET_KEY=use_python_secrets_token_urlsafe_32
DATABASE_URL=your_postgres_connection_string

# Optional (for AI features):
GEMINI_API_KEY=your_gemini_api_key
```

**Get Tesla credentials:**
1. Visit https://developer.tesla.com
2. Create new application
3. Copy Client ID and Client Secret
4. Set redirect URI to match your Replit URL

**Generate Flask secret:**
```python
import secrets
print(secrets.token_urlsafe(32))
```

✅ **Checkpoint:** All 5-6 secrets configured

### **Step 4: Install Dependencies (2 minutes)**
In Replit Shell, run:
```bash
pip install Flask pandas requests SQLAlchemy psycopg2-binary python-dotenv
```

Or create `requirements.txt`:
```
Flask==3.0.0
pandas==2.1.3
requests==2.31.0
SQLAlchemy==2.0.23
psycopg2-binary==2.9.9
python-dotenv==1.0.0
```

Then run: `pip install -r requirements.txt`

✅ **Checkpoint:** All packages installed without errors

### **Step 5: Initialize Database (1 minute)**
In Replit Shell, run:
```bash
python database.py
```

You should see:
```
✅ Database initialized
Created tables: customers, interval_data
```

✅ **Checkpoint:** Database tables created

### **Step 6: Test Tools (2 minutes)**
Test the savings calculator:
```bash
python texas_energy_calculator_v2.py your_data.csv just_energy_nights_free_credit
```

You should see savings analysis output.

✅ **Checkpoint:** Calculator runs without errors

### **Step 7: Start Application (1 minute)**
Click the big green "Run" button in Replit, or in Shell:
```bash
python main.py
```

You should see:
```
🚀 GridPay Starting Up
✅ Database initialized
✅ Tesla OAuth configured correctly
Running on http://0.0.0.0:5000
```

✅ **Checkpoint:** Application running

### **Step 8: Verify Deployment (1 minute)**
1. Click the URL at top of Replit: `https://gridpay-production.your-username.repl.co`
2. You should see GridPay landing page
3. Test Tesla OAuth: Click "Connect Tesla Account"
4. Should redirect to auth.tesla.com (not 404!)

✅ **Checkpoint:** Application accessible via URL

---

## 🧪 **Validation Tests**

### **Test 1: Savings Calculator**
```bash
python texas_energy_calculator_v2.py sandra_data.csv just_energy_nights_free_credit
```

**Expected Output:**
```
CURRENT STATE (Unoptimized):
  Monthly Bill: $74.55
  
OPTIMIZED STATE (With GridPay):
  Monthly Bill: $8.12
  
SAVINGS:
  Monthly: $66.43
  Annual: $797.16
```

✅ **Pass:** Shows realistic savings

### **Test 2: Plan Comparison**
```bash
python texas_plan_comparison.py sandra_data.csv just_energy_nights_free_credit
```

**Expected Output:**
```
🎯 RECOMMENDATION: KEEP
   🦄 DO NOT SWITCH! You're on a grandfathered plan...

Top 3 Plans:
🥇 Just Energy - $8.12/mo ✅
🥈 Reliant - $12.45/mo
🥉 Green Mountain - $385.20/mo
```

✅ **Pass:** Correctly identifies unicorn plan

### **Test 3: Bill Audit**
```bash
python texas_bill_audit.py sandra_data.csv just_energy_nights_free_credit
```

Enter Sandra's bill details when prompted.

**Expected Output:**
```
✅ Bill verified - all charges correct

VERIFIED (6):
✓ Consumption verified: 426.0 kWh
✓ Energy charges verified: $140.15
✓ Night credits verified: $70.17
✓ Total bill verified: $74.55
```

✅ **Pass:** No errors detected

### **Test 4: Tesla OAuth**
1. Visit your Replit URL
2. Click "Connect Tesla Account"
3. Log in with Tesla credentials
4. Should redirect back WITHOUT 404 error
5. Check database for saved token

```sql
SELECT email, tesla_connected_at FROM customers WHERE tesla_access_token IS NOT NULL;
```

✅ **Pass:** Token saved in database

---

## 🔥 **Common Issues & Fixes**

### **Issue 1: Tesla OAuth 404**
**Symptom:** Clicking "Connect Tesla" redirects to 404

**Fix:**
1. Check `TESLA_REDIRECT_URI` matches exactly
2. Verify redirect URI in Tesla Developer Portal
3. Restart Flask app

### **Issue 2: Database Connection Failed**
**Symptom:** `sqlalchemy.exc.OperationalError`

**Fix:**
1. Check `DATABASE_URL` is correct
2. Enable PostgreSQL in Replit (should be automatic)
3. Run `python database.py` again

### **Issue 3: Import Error**
**Symptom:** `ModuleNotFoundError: No module named 'pandas'`

**Fix:**
```bash
pip install pandas requests SQLAlchemy psycopg2-binary --break-system-packages
```

### **Issue 4: Savings Show Negative**
**Symptom:** Calculator shows customer LOSES money

**Fix:**
1. Verify CSV format matches expected columns
2. Check rate plan key is correct
3. Ensure rate plan matches customer's actual plan

### **Issue 5: Gemini API Not Working**
**Symptom:** AI features failing

**Fix:**
1. Get API key from https://makersuite.google.com/app/apikey
2. Add to Replit Secrets as `GEMINI_API_KEY`
3. Install: `pip install google-generativeai`
4. Restart app

---

## 🎯 **Next Steps After Deployment**

### **Immediate (Today):**
1. [ ] Upload your first customer's data
2. [ ] Run savings analysis
3. [ ] Test Tesla OAuth flow
4. [ ] Verify calculations against actual bill

### **Short-term (This Week):**
1. [ ] Add 3-5 beta customers
2. [ ] Validate savings projections
3. [ ] Test automated onboarding emails (if using Gemini)
4. [ ] Set up monitoring/logging

### **Medium-term (This Month):**
1. [ ] Scale to 10 customers
2. [ ] Implement customer dashboard
3. [ ] Add SMS alerts for VPP events
4. [ ] Build referral program

---

## 📊 **Success Metrics**

### **Week 1:**
- [ ] 1 customer connected
- [ ] Tesla OAuth working
- [ ] Savings calculator accurate (<5% error)
- [ ] No 404 errors

### **Week 4:**
- [ ] 5 customers connected
- [ ] Average $60+/month savings validated
- [ ] Zero billing disputes
- [ ] <5% support ticket rate

### **Week 12:**
- [ ] 10 customers connected
- [ ] $790/year per customer validated
- [ ] Customer dashboard launched
- [ ] <2% churn rate

---

## 🆘 **Getting Help**

### **Documentation:**
- Complete guide: `GRIDPAY_DEVELOPER_PACKAGE_README.md`
- Technical specs: `GridPay_Technical_Implementation_Summary.md`
- Tool usage: `USAGE_GUIDE.md`
- Deployment: `REPLIT_DEPLOYMENT.md`

### **Code Examples:**
- All Python files include usage examples at bottom
- `demo_all_tools.py` shows how to use all three tools together

### **Common Questions:**
Q: Which rate plan should I use?  
A: Check customer's actual REP bill. Most common: `just_energy_nights_free_credit`

Q: How do I add a new rate plan?  
A: Add to `TEXAS_RATE_PLANS` dict in `texas_energy_calculator_v2.py`

Q: Can I run this locally instead of Replit?  
A: Yes! Just set up PostgreSQL locally and use same .env file

Q: How do I backup the database?  
A: Replit auto-backs up. For manual: `pg_dump DATABASE_URL > backup.sql`

---

## ✅ **Final Checklist**

Before going live with customers:

- [ ] Tesla OAuth working (no 404s)
- [ ] Savings calculator accurate (<5% error on test data)
- [ ] Database initialized with all tables
- [ ] All environment variables set
- [ ] Tested with at least 1 real customer's data
- [ ] Bill audit verified against actual bill
- [ ] Monitoring/logging enabled
- [ ] Error handling tested
- [ ] Backup strategy in place
- [ ] Customer support plan ready

---

**🎉 Congratulations! GridPay is now live!**

Your customers can start saving money and earning VPP revenue.

**Next:** Follow the 52-week roadmap in `GridPay_Technical_Implementation_Summary.md` to scale to 500+ customers.

---

**GridPay - Bringing the power back to the people, literally.** ⚡
