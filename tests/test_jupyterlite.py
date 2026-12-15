import json
from notebook_pdf import _jupyterlite as lite
import pytest

def write(path, token, cell_id='a'):
    path.write_text(json.dumps({'cells':[{'id':cell_id,'outputs':[{'data':{'application/javascript':token}}]}]}))

def test_fresh_snapshot(tmp_path):
    write(tmp_path/'old.ipynb','old')
    assert lite.find_snapshot(tmp_path,'fresh','a') is None
    write(tmp_path/'new.ipynb','fresh')
    assert lite.find_snapshot(tmp_path,'fresh','a')[0].name=='new.ipynb'

def test_wrong_cell(tmp_path):
    write(tmp_path/'new.ipynb','fresh','b')
    with pytest.raises(RuntimeError,match='Wrong'):
        lite.find_snapshot(tmp_path,'fresh','a')

def test_ambiguous(tmp_path):
    for name in ['a','b']: write(tmp_path/(name+'.ipynb'),'fresh')
    with pytest.raises(RuntimeError,match='Ambiguous'):
        lite.find_snapshot(tmp_path,'fresh','a')

def test_plain_text_not_marker(tmp_path):
    (tmp_path/'a.ipynb').write_text(json.dumps({'cells':[{'outputs':[{'text':'fresh'}]}]}))
    assert lite.find_snapshot(tmp_path,'fresh','a') is None
