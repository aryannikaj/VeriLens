def test_profile(account,client):
    form,h,_ = account()
    url = "/api/v1/users/me"
    assert client.patch(url,headers=h,json={"full_name":"Edited"}).json()["data"]["full_name"] == "Edited"
    for key in ["email","is_active","id","password_hash"]:
        assert client.patch(url,headers=h,json={"full_name":"Bad",key:"fake"}).status_code == 422
    new = "  長い passphrase 🔐  "
    for old, code in [("incorrect",400),(form["password"],200)]:
        assert client.post(url+"/password",headers=h,json={"current_password":old,"new_password":new}).status_code == code
    assert client.post("/api/v1/auth/login",json=form).status_code == 401
    assert client.post("/api/v1/auth/login",json={**form,"password":new}).status_code == 200
