from uuid import UUID
from sqlalchemy import select
from app.models import DetectionFinding
from app.services import analysis_service as service
from app.schemas.history import Finding


def test_records(account,client,db):
    _,a,key = account()
    _,b,_ = account()
    owner = UUID(key)
    url = "/api/v1/history"
    assert client.get(url,headers=a).json()["data"]["total"] == 0
    record = service.create_analysis_record(db,owner,"image","Photo.png")
    service.update_analysis_status(db,owner,record.id,"processing")
    service.save_detection_findings(db,owner,record.id,[Finding(finding_type="test",description="Fixture",severity="info")])
    service.mark_analysis_failed(db,owner,record.id)
    service.create_analysis_record(db,owner,"audio")
    db.commit()
    db.expunge_all()
    assert client.get(url+"?page_size=1&page=2",headers=a).json()["data"]["total_pages"] == 2
    assert client.get(url+"?search=pho&classification=analysis_failed&modality=image",headers=a).json()["data"]["total"] == 1
    assert client.get(url,headers=b).json()["data"]["total"] == 0
    for query in ["page_size=101","modality=bad","start_date=2025-02-01&end_date=2024-01-01"]:
        assert client.get(url+"?"+query,headers=a).status_code == 422
    link = url+"/"+str(record.id)
    assert client.get(link,headers=b).status_code == client.delete(link,headers=b).status_code == 404
    assert client.get(link,headers=a).json()["data"]["findings"][0]["severity"] == "info"
    db.expunge_all()
    assert client.delete(link,headers=a).status_code == 200
    assert not db.scalar(select(DetectionFinding).where(DetectionFinding.analysis_id==record.id))
