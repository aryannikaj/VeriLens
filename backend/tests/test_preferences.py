def test_prefs(account,client,db):
    _,a,_ = account()
    _,b,key = account()
    url = "/api/v1/preferences"
    for body,code in [({"theme":"blue"},422),({"theme":"dark","user_id":key},422),({"theme":"dark"},200)]:
        assert client.patch(url,headers=a,json=body).status_code == code
    db.expire_all()
    for h,theme in [(a,"dark"),(b,"system")]:
        assert client.get(url,headers=h).json()["data"]["theme"] == theme
