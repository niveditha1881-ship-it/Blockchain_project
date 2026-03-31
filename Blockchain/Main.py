from flask import Flask, render_template, request, redirect, url_for, session
import json
from web3 import Web3, HTTPProvider
import hashlib
from hashlib import sha256
import os
import datetime
import sqlite3
import pandas as pd
import qrcodegen as qrg
import qrreader as qrr
import joblib
import numpy as np

app = Flask(__name__)

app.secret_key = 'welcome'
global uname, details
model = joblib.load("best_model.pkl")
label_encoder = joblib.load("label_encoder.pkl")
# Feature names (must match training order)
feature_names = [
    'Soil Moisture', 'Temperature', 'Soil Humidity', 'Time',
    'Air temperature (C)', 'Wind speed (Km/h)', 'Air humidity (%)',
    'Wind gust (Km/h)', 'Pressure (KPa)'
]


def readDetails(contract_type):
    global details
    details = ""
    blockchain_address = 'http://127.0.0.1:9545' #Blokchain connection IP
    web3 = Web3(HTTPProvider(blockchain_address))
    web3.eth.defaultAccount = web3.eth.accounts[0]
    compiled_contract_path = 'CounterFeit.json' #counter feit contract code
    deployed_contract_address = '0x5FDCca3F58990688C84843C83b8eC71d2c615883' #hash address to access counter feit contract
    with open(compiled_contract_path) as file:
        contract_json = json.load(file)  # load contract info as JSON
        contract_abi = contract_json['abi']  # fetch contract's abi - necessary to call its functions
    file.close()
    contract = web3.eth.contract(address=deployed_contract_address, abi=contract_abi) #now calling contract to access data
    if contract_type == 'adduser':
        details = contract.functions.getUserDetails().call()
    if contract_type == 'productdata':
        details = contract.functions.getProductDetails().call()
    if contract_type == 'sensordata':
        details = contract.functions.getSensorDetails().call()
    if len(details) > 0:
        if 'empty' in details:
            details = details[5:len(details)]    
    print("details==",details)    

def saveDataBlockChain(currentData, contract_type):
    global details
    global contract
    details = ""
    blockchain_address = 'http://127.0.0.1:9545'
    web3 = Web3(HTTPProvider(blockchain_address))
    web3.eth.defaultAccount = web3.eth.accounts[0]
    compiled_contract_path = 'CounterFeit.json' #Counter feit contract file
    deployed_contract_address = '0x5FDCca3F58990688C84843C83b8eC71d2c615883' #contract address
    with open(compiled_contract_path) as file:
        contract_json = json.load(file)  # load contract info as JSON
        contract_abi = contract_json['abi']  # fetch contract's abi - necessary to call its functions
    file.close()
    contract = web3.eth.contract(address=deployed_contract_address, abi=contract_abi)
    readDetails(contract_type)
    if contract_type == 'adduser':
        details+=currentData
        msg = contract.functions.setUserDetails(details).transact()
        tx_receipt = web3.eth.waitForTransactionReceipt(msg)
    if contract_type == 'productdata':
        details+=currentData
        msg = contract.functions.setProductDetails(details).transact()
        tx_receipt = web3.eth.waitForTransactionReceipt(msg)
    if contract_type == 'sensordata':
        details+=currentData
        msg = contract.functions.setSensorDetails(details).transact()
        tx_receipt = web3.eth.waitForTransactionReceipt(msg)

@app.route('/index', methods=['GET', 'POST'])
def index():
    return render_template('index.html', msg='')

@app.route('/Login', methods=['GET', 'POST'])
def Login():
   return render_template('login.html', msg='')
@app.route('/SLogin', methods=['GET', 'POST'])
def SLogin():
   return render_template('SLogin.html', msg='')
@app.route('/RLogin', methods=['GET', 'POST'])
def RLogin():
   return render_template('RLogin.html', msg='')

@app.route('/AdminLogin', methods=['GET', 'POST'])
def AdminLogin():
   return render_template('AdminLogin.html', msg='')
@app.route('/AddSoilData',methods=['GET','POST'])
def AddSoilData():
    return render_template("addsensordata.html",feature_names=feature_names)

@app.route('/AdminLoginAction', methods=['GET', 'POST'])
def AdminLoginAction():
    global uname
    if request.method == 'POST' and 't1' in request.form and 't2' in request.form:
        user = request.form['t1']
        password = request.form['t2']
        if user == "admin" and password == "admin":
            return render_template('AdminScreen.html', msg="Welcome "+user)
        else:
            return render_template('Login.html', msg="Invalid login details")

@app.route('/Signup', methods=['GET', 'POST'])
def Signup():
    return render_template('signup.html', msg='')

@app.route('/AccessData', methods=['GET', 'POST'])
def AccessData():
    return render_template('AccessData.html', msg='')
@app.route('/LoginAction', methods=['GET', 'POST'])
def LoginAction():
    global uname
    if request.method == 'POST' and 't1' in request.form and 't2' in request.form:
        user = request.form['t1']
        password = request.form['t2']
        status = "none"

        readDetails('adduser')
        arr = details.split("\n")
        print("arr==",arr)

        for i in range(len(arr) - 1):
            array = arr[i].split("#")
            print("array==",array)
            if array[0] == user and array[1] == password:
                uname = user
                role = array[5]
                if role == "Consumer":
                    status = "success"
                elif role == "Distributer":
                    status = "dsuccess"
                elif role == "Retailer":
                    status = "rsuccess"
                break

        if status == "success":
            return render_template('UserScreen.html', msg="Welcome " + uname)
        elif status == "dsuccess":
            return render_template('SUserScreen.html', msg="Welcome " + uname)
        elif status == "rsuccess":
            return render_template('RUserScreen.html', msg="Welcome " + uname)
        else:
            return render_template('Login.html', msg="Invalid login details")

    return render_template('Login.html', msg="Invalid request method or missing form fields")
@app.route('/predict', methods=['POST'])
def predict():
    try:
        # Convert form input to feature list
        input_features = [float(request.form[feature]) for feature in feature_names]

        # Create a DataFrame with feature names to avoid sklearn warning
        input_df = pd.DataFrame([input_features], columns=feature_names)
        print("input_df==",input_df)

        # Make prediction
        prediction = model.predict(input_df)[0]
        print("prediction==",prediction)

        # Decode predicted label
        prediction_label = label_encoder.inverse_transform([prediction])[0]
        print("prediction_label==",prediction_label)

        # Format data for logging/saving
        data = str(input_features) + "#" + str(prediction_label) + "\n"
        print("data==", data)

        # Save to blockchain
        saveDataBlockChain(data, "sensordata")

        # Render success template
        return render_template(
            'addsensordata.html',
            prediction=prediction_label,
            feature_names=feature_names,
            msg="Data Saved in blockchain"
        )

    except Exception as e:
        print("{str(e)}==",{str(e)})
        # Render error in template
        return render_template(
            'addsensordata.html',
            prediction=f"Error: {str(e)}",
            feature_names=feature_names
        )

@app.route('/SLoginAction', methods=['GET', 'POST'])
def SLoginAction():
    global uname
    if request.method == 'POST' and 't1' in request.form and 't2' in request.form:
        user = request.form['t1']
        password = request.form['t2']
        status = "none"
        readDetails('adduser')
        arr = details.split("\n")
        for i in range(len(arr)-1):
            array = arr[i].split("#")
            if array[0] == user and array[1] == password and array[5]=="Distributer":
                uname = user
                status = "success"
                break
        if status == "success":
            return render_template('SUserScreen.html', msg="Welcome "+uname)
        else:
            return render_template('Login.html', msg="Invalid login details")
@app.route('/RLoginAction', methods=['GET', 'POST'])
def RLoginAction():
    global uname
    if request.method == 'POST' and 't1' in request.form and 't2' in request.form:
        user = request.form['t1']
        password = request.form['t2']
        status = "none"
        readDetails('adduser')
        arr = details.split("\n")
        for i in range(len(arr)-1):
            array = arr[i].split("#")
            if array[0] == user and array[1] == password and array[5]=="Retailer":
                uname = user
                status = "success"
                break
        if status == "success":
            return render_template('RUserScreen.html', msg="Welcome "+uname)
        else:
            return render_template('Login.html', msg="Invalid login details")

@app.route('/ViewProduct', methods=['GET', 'POST'])
def ViewProduct():
    if request.method == 'GET':
        
        font = '<font size="" color="black">'
        arr = ['Product Id', 'Product Name', 'Product Price', 'Farmer Details', 'Farming Method Details']
        output = ""
        readDetails('productdata')
        arr = details.split("\n")
        for i in range(len(arr)-1):
            array = arr[i].split("#")
            output += "<tr><td>"+array[0]+"</td>"
            output += "<td>"+array[1]+"</td>"
            output += "<td>"+array[2]+"</td>"
            output += "<td>"+array[3]+"</td>"
            output += "<td>"+array[4]+"</td></tr>"            
        output+="<br/><br/><br/><br/><br/><br/>"
        
        return render_template('ViewProduct.html', msg=output)         
@app.route('/ViewUsers', methods=['GET', 'POST'])
def ViewUsers():
    if request.method == 'GET':
        output = ''
        readDetails('adduser')
        arr = details.split("\n")
        for i in range(len(arr)-1):
            array = arr[i].split("#")
            user_type_class = f"type-{array[5].lower()}" if array[5] else "type-consumer"
            output += f'''
            <tr>
                <td class="username">{array[0]}</td>
                <td class="password">••••••••</td>
                <td class="phone">{array[2]}</td>
                <td class="email">{array[3]}</td>
                <td class="address">{array[4]}</td>
                <td><span class="user-type {user_type_class}">{array[5]}</span></td>
            </tr>
            '''
        return render_template('ViewUser.html', msg=output)
        
        
@app.route('/SignupAction', methods=['GET', 'POST'])
def SignupAction():
    if request.method == 'POST':
        global details
        uname = request.form['t1']
        password = request.form['t2']
        phone = request.form['t3']
        email = request.form['t4']
        address = request.form['t5']
        utype=request.form['t6']
        status = "none"
        readDetails('adduser')
        arr = details.split("\n")
        status = "none"
        for i in range(len(arr)-1):
            array = arr[i].split("#")
            if array[0] == uname:
                status = uname+" Username already exists"
                break
        if status == "none":
            data = uname+"#"+password+"#"+phone+"#"+email+"#"+address+"#"+utype+"\n"
            saveDataBlockChain(data,"adduser")
            context = "User signup task completed"
            return render_template('signup.html', msg=context)
        else:
            return render_template('signup.html', msg=status)

@app.route('/Logout')
def Logout():
    return render_template('index.html', msg='')

@app.route('/AddProduct', methods=['GET', 'POST'])
def AddProduct():
   return render_template('AddProduct.html', msg='')
@app.route('/qrgen', methods=['GET','POST'])
def qrgen():
    pid = request.form['t1']
    pname = request.form['t2']
    qrg.process(pid,pname)
    return render_template('AddProduct1.html', pid=pid,pname=pname,msg="QR code Geerated Successfully")
@app.route('/imgupload',methods=['GET','POST'])
def imgupload():
    if request.method=='POST':
        pid = request.form['t1']
        pname = request.form['t2']
        img = request.files['my_image']
        img_path = "static/products/" + img.filename
        img.save(img_path)
        conn= sqlite3.connect("Database.db")
        cmd="SELECT * FROM product WHERE pid='"+pid+"'"
        print(cmd)
        cursor=conn.execute(cmd)
        isRecordExist=0
        for row in cursor:
            isRecordExist=1
        if(isRecordExist==1):
                print("Username Already Exists")
                return render_template("AddProduct.html",msg="Image Id Already exist")
        else:
                print("insert")
                cmd="INSERT INTO product Values('"+str(pid)+"','"+str(img_path)+"','"+str(pname)+"')"
                print(cmd)
                print("Inserted Successfully")
                conn.execute(cmd)
                conn.commit()
                conn.close() 
                return render_template('AddProduct.html', msg="Image Uploaded Successfully")


@app.route('/AddProductAction', methods=['GET', 'POST'])
def AddProductAction():
    if request.method == 'POST':
        pid = request.form['t1']
        pname = request.form['t2']
        price = request.form['t3']
        manufacture = request.form['t4']
        company = request.form['t5']
        barcode = request.files['t6']
        contents = barcode.read()
        current_time = datetime.datetime.now() 
        digital_signature = sha256(contents).hexdigest()
        data = pid+"#"+pname+"#"+price+"#"+manufacture+"#"+company+"#"+str(current_time)+"#"+digital_signature+"\n"
        print("Data==",data)
        saveDataBlockChain(data,"productdata")
        context = "Product details added with id : "+pid+"<br/>Generated Digital Signatures : "+digital_signature
        return render_template('AddProduct2.html',pid=pid,pname=pname, msg=context)
@app.route('/SRetrieveData',methods=['GET','POST'])
def SRetrieveData():
    return render_template('SretrieveData.html',msg='')
        
@app.route('/RetrieveData', methods=['GET', 'POST'])
def RetrieveData():
   return render_template('RetrieveData.html', msg='')
@app.route('/SRetrieveDataAction',methods=['GET','POST'])
def SRetrieveDataAction():
    if request.method == 'POST':
        pid = request.form['t1']
        output =[]
        conn= sqlite3.connect("Database.db")
        cmd="SELECT * FROM product WHERE pid='"+pid+"'"
        cursor=conn.execute(cmd)
        imagepath=""
        for row in cursor:
            print("row=",row)
            imagepath=row[1]
        print("imagepath==es==",imagepath)                
        arr = ['Product ID', 'Product Name', 'Product Price', 'Manufacturing Details', 'Company Details', 'Date & Time', 'Barcode Digital Signatures']
        
                  
        readDetails('productdata')
        arr = details.split("\n")
        for i in range(len(arr)-1):
            array = arr[i].split("#")
            if array[0] == pid:
                output.append(array[0])
                output.append(array[1])
                output.append(array[2])
                output.append(array[3])
                output.append(array[4])
                output.append(array[5])
                output.append(array[6])
        #print("Output=="+output)
        return render_template('SViewDetails.html', msg=output,image_path=imagepath)  
@app.route('/RRetrieveData', methods=['GET', 'POST'])
def RRetrieveData():
   return render_template('RRetrieveData.html', msg='')
@app.route('/RRetrieveDataAction',methods=['GET','POST'])
def RRetrieveDataAction():
    if request.method == 'POST':
        pid = request.form['t1']
        output =[]
        conn= sqlite3.connect("Database.db")
        cmd="SELECT * FROM product WHERE pid='"+pid+"'"
        cursor=conn.execute(cmd)
        imagepath=""
        for row in cursor:
            print("row=",row)
            imagepath=row[1]
        print("imagepath==es==",imagepath)                
        arr = ['Product ID', 'Product Name', 'Product Price', 'Manufacturing Details', 'Company Details', 'Date & Time', 'Barcode Digital Signatures']
        
                  
        readDetails('productdata')
        arr = details.split("\n")
        for i in range(len(arr)-1):
            array = arr[i].split("#")
            if array[0] == pid:
                output.append(array[0])
                output.append(array[1])
                output.append(array[2])
                output.append(array[3])
                output.append(array[4])
                output.append(array[5])
                output.append(array[6])
        #print("Output=="+output)
        return render_template('RViewDetails.html', msg=output,image_path=imagepath)  


@app.route('/RetrieveDataAction', methods=['GET', 'POST'])
def RetrieveDataAction():
    if request.method == 'POST':
        pid = request.form['t1']
        output = []
        conn = sqlite3.connect("Database.db")
        cmd = "SELECT * FROM product WHERE pid='" + pid + "'"
        cursor = conn.execute(cmd)
        imagepath = ""
        for row in cursor:
            print("row=", row)
            imagepath = row[1]  # Assuming image path is in the second column
        print("imagepath==", imagepath)                
        
        # Read product data from file
        readDetails('productdata')
        arr = details.split("\n")
        product_found = False
        
        for i in range(len(arr)-1):
            array = arr[i].split("#")
            if array[0] == pid:
                output.append(array[0])  # Product ID
                output.append(array[1])  # Product Name
                output.append(array[2])  # Product Price
                output.append(array[3])  # Farmer Details
                output.append(array[4])  # Farming Method Details
                output.append(array[5])  # Date & Time
                output.append(array[6])  # Barcode Digital Signatures
                product_found = True
                break
        
        conn.close()
        
        if product_found:
            return render_template('ViewDetails.html', msg=output, image_path=imagepath)
        else:
            return render_template('RetrieveData.html', msg="Product not found!")
    
    return redirect('/RetrieveData') 

@app.route('/AuthenticateScan', methods=['GET', 'POST'])
def AuthenticateScan():
   return render_template('AuthenticateScan.html', msg='')

@app.route('/viewpred', methods=['GET','POST'])
def viewpred():
    if request.method == 'GET':
        output = ''
        readDetails('sensordata')
        arr = details.split("\n")
        
        for i in range(len(arr)-1):
            # Remove brackets and split by comma
            data_str = arr[i].replace('[', '').replace(']', '').strip()
            array = data_str.split(',')
            
            # Clean up each value
            cleaned_array = []
            for val in array:
                cleaned_val = val.strip()
                # Remove any quotes if present
                cleaned_val = cleaned_val.replace('"', '').replace("'", "")
                cleaned_array.append(cleaned_val)
            
            # Extract prediction (last element)
            #prediction = cleaned_array[-1] if cleaned_array else ''
            #print("prediction==",prediction)
            parts = arr[i].split('#', 1)
            print("cleaned_array[8]==",cleaned_array[8])
            cleaned_array[8]=cleaned_array[8].split('#')[0]
            print("cleaned_array[8]==2",cleaned_array[8])
            
            # Determine prediction class based on the prediction value
            prediction_lower = parts
            if 'ON' in prediction_lower or 'optimal' in prediction_lower or 'high' in prediction_lower:
                prediction_class = 'ON'
                display_prediction = 'ON'
            
            else:
                # Default classification based on sensor values
                prediction_class = 'OFF'
                display_prediction = 'OFF'
            
            # Generate table row
            output += f'''
            <tr>
                <td class="sensor-value">{cleaned_array[0] if len(cleaned_array) > 0 else 'N/A'}</td>
                <td class="sensor-value">{cleaned_array[1] if len(cleaned_array) > 1 else 'N/A'}</td>
                <td class="sensor-value">{cleaned_array[2] if len(cleaned_array) > 2 else 'N/A'}</td>
                <td class="sensor-value">{cleaned_array[3] if len(cleaned_array) > 3 else 'N/A'}</td>
                <td class="sensor-value">{cleaned_array[4] if len(cleaned_array) > 4 else 'N/A'}</td>
                <td class="sensor-value">{cleaned_array[5] if len(cleaned_array) > 5 else 'N/A'}</td>
                <td class="sensor-value">{cleaned_array[6] if len(cleaned_array) > 6 else 'N/A'}</td>
                <td class="sensor-value">{cleaned_array[7] if len(cleaned_array) > 7 else 'N/A'}</td>
                <td class="sensor-value">{cleaned_array[8] if len(cleaned_array) > 8 else 'N/A'}</td>
                <td><span class="prediction-value {prediction_class}">{display_prediction}</span></td>
            </tr>
            '''
        
        return render_template('ViewpredDetails.html', msg=output)


@app.route('/AuthenticateScanAction', methods=['GET', 'POST'])
def AuthenticateScanAction():
    if request.method == 'POST':
        barcode = request.files['t1']
        contents = barcode.read()
        digital_signature = sha256(contents).hexdigest();
        output = []
        font = '<font size="" color="black">'
        arr = ['Product ID', 'Product Name', 'Product Price', 'Manufacturing Details', 'Company Details', 'Date & Time', 'Barcode Digital Signatures']
        imagepath=""
        
        readDetails('productdata')
        arr = details.split("\n")
        flag = 0
        for i in range(len(arr)-1):
            array = arr[i].split("#")
            print("digital_signature==",str(digital_signature))
            print("array[6]==",str(array[6]))
            if array[6] == digital_signature:
                flag = 1
                output.append(array[0])
                output.append(array[1])
                output.append(array[2])
                output.append(array[3])
                output.append(array[4])
                output.append(array[5])
                output.append(array[6])
                #break
        if flag == 0:
            output.append("Bar code Authenetication failed It is a Fake Product")
        else:
            pid=array[0]
            conn= sqlite3.connect("Database.db")
            cmd="SELECT * FROM product WHERE pid='"+pid+"'"
            cursor=conn.execute(cmd)
            for row in cursor:
                print("row=",row)
                imagepath=row[1]
        
        print("imagepath==es==",imagepath)
        return render_template('ViewDetails.html', msg=output,image_path=imagepath)


if __name__ == '__main__':
    app.run()










