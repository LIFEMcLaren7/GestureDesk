from PyInstaller.utils.hooks import collect_data_files,collect_dynamic_libs
resources=[(f+'.onnx','.') for f in ['body','pose','det','yunet','sface']]
resources += [('gesture.ico','.'),('mark.png','.')]
resources += collect_data_files('customtkinter')
a=Analysis(['app.py'],datas=resources,binaries=collect_dynamic_libs('openvino'),
           hiddenimports=['openvino.frontend.onnx'],excludes=['pytest','torch','tensorflow','matplotlib','IPython'])
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,[],exclude_binaries=True,name='GestureDesk',console=False,
        icon='gesture.ico',contents_directory='GestureDesk.runtime',upx=False)
coll=COLLECT(exe,a.binaries,a.datas,name='GestureDesk',upx=False)
