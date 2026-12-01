import io
import tempfile
import unittest
import zipfile
from pathlib import Path
import numpy as np
import analyzer as a
from fixtures import make_fixture


class AnalyzerTests(unittest.TestCase):
    def test_components_transforms_dimensions_and_part_colors(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=make_fixture(Path(tmp)/'fixture.3mf')
            result=a.analyze_plate(p,1)
            self.assertEqual(result['dimensions'],[16,16,37])
            self.assertEqual(result['bounds'],[[20,30,0],[36,46,37]])
            self.assertEqual(result['slots'],[1,2])
            self.assertEqual(result['faces'],24)
            self.assertTrue(all(o['boundary_edges']==0 and o['nonmanifold_edges']==0 for o in result['objects']))
            self.assertNotIn('grams',result['stats'])
            self.assertTrue(any(c['title']=='Acima da mesa' or 'mesa' in c['title'].lower() for c in result['checks']))

    def test_inch_units(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=make_fixture(Path(tmp)/'inch.3mf',unit='inch')
            result=a.analyze_plate(p,1)
            np.testing.assert_allclose(result['dimensions'],[406.4,406.4,939.8])

    def test_negative_instance_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=make_fixture(Path(tmp)/'bad.3mf',instance='-1')
            with self.assertRaises(ValueError):a.analyze_plate(p,1)

    def test_missing_filament_weight_not_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'stats.zip'
            with zipfile.ZipFile(p,'w') as z:z.writestr('Metadata/slice_info.config','<config><plate><metadata key="index" value="1"/><filament id="1"/></plate></config>')
            with zipfile.ZipFile(p) as z:self.assertNotIn('grams',a.slice_records(z)['1'])

    def test_slicer_only_avoids_geometry_and_reads_embedded_gcode(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=make_fixture(Path(tmp)/'sliced.3mf')
            with zipfile.ZipFile(p,'a') as z:
                z.writestr('Metadata/plate_1.gcode','; total estimated time: 2m 3s\n; total filament weight [g] : 4.5\nM83\nG1 Z.2\nG1 X10 E.1\n')
            original=a.file_hash(p)
            cap=a.MAX_FACES
            try:
                a.MAX_FACES=1
                result=a.analyze_slicer_data(p,1)
            finally:a.MAX_FACES=cap
            self.assertEqual(result['stats']['seconds'],123)
            self.assertEqual(result['stats']['grams'],4.5)
            self.assertEqual(result['triangles'],[])
            self.assertEqual(a.file_hash(p),original)

    def test_slice_record_totals(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'stats.zip'
            with zipfile.ZipFile(p,'w') as z:z.writestr('Metadata/slice_info.config','<config><plate><metadata key="index" value="2"/><metadata key="prediction" value="5400"/><filament used_g="10.2"/><filament used_g="2.3"/></plate></config>')
            with zipfile.ZipFile(p) as z:r=a.slice_records(z)['2']
            self.assertEqual(r['seconds'],5400)
            self.assertEqual(r['grams'],12.5)

    def test_bambu_gcode_3mf_without_editable_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'export.gcode.3mf'
            with zipfile.ZipFile(p,'w') as z:
                z.writestr('Metadata/plate_2.gcode','; total estimated time: 3m 4s\n; total filament weight [g] : 5.5\nM83\nG1 Z.2\nG1 X10 E.1\n')
            doc=a.catalog(p)
            self.assertFalse(doc['geometry_available'])
            self.assertEqual(doc['plates'][0]['id'],2)
            r=a.analyze_plate(p,2,doc)
            self.assertEqual(r['stats']['seconds'],184)
            self.assertEqual(r['stats']['grams'],5.5)
            self.assertEqual(r['triangles'],[])

    def test_mesh_face_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=make_fixture(Path(tmp)/'big.3mf')
            cap=a.MAX_FACES
            try:
                a.MAX_FACES=5
                with self.assertRaises(ValueError):a.analyze_plate(p,1)
            finally:a.MAX_FACES=cap

    def test_invalid_plate(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=make_fixture(Path(tmp)/'fixture.3mf')
            with self.assertRaises(ValueError):a.analyze_plate(p,99)
    def test_transform_translation_and_rotation(self):
        m=a.matrix('0 1 0 -1 0 0 0 0 1 10 20 30')
        np.testing.assert_allclose(np.array([2,3,4,1])@m,[7,22,34,1])
        with self.assertRaises(ValueError):a.matrix('1 2')

    def test_reject_entities(self):
        with self.assertRaises(ValueError):a.xml(b'<!DOCTYPE x [<!ENTITY a "bad">]><x/>')
        with self.assertRaises(ValueError):a.xml('<!DOCTYPE x><x/>'.encode('utf-16'))

    def test_gcode_unsupported_units_and_extreme_coordinates(self):
        with self.assertRaises(ValueError):a.parse_gcode(io.BytesIO(b'G20\n'))
        with self.assertRaises(ValueError):a.parse_gcode(io.BytesIO(b'G1 X99999999999999\n'))

    def test_gcode_modes_reset_and_header(self):
        data=b'''; estimated printing time (normal mode) = 1h 2m 3s
; filament used [g] = 12.4, 3.6
G90
M82
G1 X0 Y0 Z0.2
; FEATURE: Outer wall
G1 X10 E1
G92 E0
G1 X20 E2
M83
G1 Y10 E0.5
; FEATURE: Support
G1 X10 E0.5
T1
'''
        result=a.parse_gcode(io.BytesIO(data),len(data))
        self.assertEqual(result['stats']['seconds'],3723)
        self.assertEqual(result['stats']['grams'],16)
        self.assertEqual(result['stats']['extrusion_mm'],{'modelo':3.5,'suporte':.5})
        self.assertEqual(len(result['segments']),4)
        self.assertEqual(result['layers'],[.2])

    def test_missing_estimates_are_not_zero(self):
        result=a.parse_gcode(io.BytesIO(b'G1 X10 E1\n'))
        self.assertNotIn('grams',result['stats'])
        self.assertNotIn('seconds',result['stats'])

    def test_bambu_two_times_and_leading_decimal(self):
        data=b'; model printing time: 1h 25m 27s; total estimated time: 1h 31m 44s\nM83\nG1 Z.2\nG1 X10 E.00583\n'
        result=a.parse_gcode(io.BytesIO(data))
        self.assertEqual(result['stats']['seconds'],5504)
        self.assertAlmostEqual(result['stats']['extrusion_mm']['outros'],.00583)
        self.assertEqual(len(result['segments']),1)

    def test_contact_disconnected_regions(self):
        groups=[np.array([[[0.,0.],[2.,0.],[0.,2.]],[[8.,8.],[10.,8.],[8.,10.]]])]
        result=a.contact_map(groups,np.array([0.,0.]),np.array([10.,10.]))
        self.assertEqual(result['islands'],2)
        self.assertEqual(result['small_islands'],2)

    def test_bounded_zip_and_missing_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'bad.3mf'
            with zipfile.ZipFile(path,'w') as z:z.writestr('x','hello')
            with self.assertRaises(ValueError):a.catalog(path)


if __name__=='__main__': unittest.main()
