# NGẪM 3D pilot (isolated)
An editable Blender scene, two original stylized characters made from meshes, reusable props, handoff choreography, head/eye/mouth animation and camera keyframes. This is a blocking prototype, not a production-quality deforming skeletal rig.
Build: `blender -b -t 4 -P engine/ngam3d/studio.py -- preview3d`; use audio.py and the isolated workflow for MP4.
No paid animation API, no production deployment, no publishing. A real production rig (skinned mesh, IK, facial shapes, action library) and an HDVideo job-schema bridge remain future work. Workbench renders on CPU/software GL, 540x960 12 source fps, 24 encoded fps.
