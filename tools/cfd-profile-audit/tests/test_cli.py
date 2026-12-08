import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from cfd_profile_audit.cli import main

ROOT=Path(__file__).resolve().parents[1]

class CLITests(unittest.TestCase):
    def run_cli(self,*args):
        proc=subprocess.run([sys.executable,'-m','cfd_profile_audit',*args],text=True,capture_output=True,cwd=ROOT)
        return proc

    def test_demo_can_create_svg_and_data_without_network(self):
        with TemporaryDirectory() as d:
            p=self.run_cli('demo','--plot',str(Path(d)/'demo.svg'),'--write-csv',d,'--json')
            self.assertEqual(p.returncode,0,p.stderr)
            obj=json.loads(p.stdout)
            self.assertEqual(obj['naive_clamped_rmse'],0)
            self.assertTrue((Path(d)/'demo.svg').is_file())
            self.assertTrue((Path(d)/'computed.csv').is_file())

    def test_user_csv_strict_error_and_overlap(self):
        with TemporaryDirectory() as d:
            p=self.run_cli('demo','--write-csv',d)
            self.assertEqual(p.returncode,0,p.stderr)
            args=('compare',str(Path(d)/'reference.csv'),str(Path(d)/'computed.csv'),'--coordinate','y','--field','u','--json')
            strict=self.run_cli(*args)
            self.assertEqual(strict.returncode,1,strict.stderr)
            self.assertEqual(json.loads(strict.stdout)['supported_reference_samples'],13)
            overlap=self.run_cli(*args,'--mode','overlap')
            self.assertEqual(overlap.returncode,0,overlap.stderr)
            self.assertEqual(json.loads(overlap.stdout)['verdict'],'OVERLAP_ONLY')

    def test_invalid_input_exit_2(self):
        with TemporaryDirectory() as d:
            a=Path(d)/'ref.csv';b=Path(d)/'computed.csv'
            a.write_text('y,u\n1,0\n2,0\n')
            b.write_text('y,u\n2,0\n2,1\n')
            p=self.run_cli('compare',str(a),str(b))
            self.assertEqual(p.returncode,2)
            self.assertIn('duplicates',p.stderr)

    def test_compare_and_audit_reject_the_same_bad_csv_shapes(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            reference, computed = root / 'ref.csv', root / 'computed.csv'
            computed.write_text('y,u,note\n0,0,first\n4,4,last\n', encoding='utf-8')
            for data, message in (
                ('y,u,note,"note"\n0,0,a,b\n', 'duplicate column names'),
                ('y,u,note\n0,0\n', 'has 2 cells; expected 3'),
                ('y,u,note\n0,0,a,b\n', 'has 4 cells; expected 3'),
                ('y,u,note\n0,0,"unterminated\n', 'invalid CSV at line 2'),
                ('y,u,note\n0,0,"first\nrow"\n4,4\n', 'CSV row at line 4 has 2 cells; expected 3'),
                ('y,u,note\n0,bad,first\n4,4\n', 'CSV row at line 3 has 2 cells; expected 3'),
            ):
                reference.write_text(data, encoding='utf-8')
                for command in ('compare', 'audit'):
                    with self.subTest(command=command, message=message):
                        result = self.run_cli(command, str(reference), str(computed), '--json')
                        self.assertEqual(result.returncode, 2, result.stdout)
                        self.assertIn(message, result.stderr)

    def test_compare_and_audit_accept_quoted_bom_csv_and_sort(self):
        with TemporaryDirectory() as directory:
            profile = Path(directory) / 'profile.csv'
            profile.write_bytes(('"y, station","u ""value""",note\r\n'
                                 '"4","4","last, note"\r\n'
                                 '"0","0","first\r\nnote"\r\n').encode('utf-8-sig'))
            args = (str(profile), str(profile), '--coordinate', 'y, station',
                    '--field', 'u "value"', '--sort', '--max-gap', '4', '--json')
            compare = self.run_cli('compare', *args, '--max-rmse', '0')
            self.assertEqual(compare.returncode, 0, compare.stderr)
            result = json.loads(compare.stdout)
            self.assertEqual(result['reference_domain'], [0.0, 4.0])
            self.assertTrue(result['full_domain_eligible'])

            intake = self.run_cli('audit', *args, '--declarations', str(ROOT / 'examples/preflight.json'))
            self.assertEqual(intake.returncode, 0, intake.stderr)
            support = json.loads(intake.stdout)['numeric_support']
            self.assertEqual(support['reference_domain'], [0.0, 4.0])
            self.assertEqual(support['interpolation_gap'], 'PASS')
            self.assertTrue(support['full_domain_eligible'])

    def test_preflight_and_intake_explain_endpoint_only_gap(self):
        with TemporaryDirectory() as directory:
            profile = Path(directory) / 'endpoints.csv'
            profile.write_text('y,u\n0,0\n4,4\n', encoding='utf-8')
            metadata = str(ROOT / 'examples/preflight.json')
            args = (str(profile), str(profile), '--max-gap', '2', '--json')
            compare = self.run_cli('compare', *args, '--preflight', metadata, '--max-rmse', '0')
            self.assertEqual(compare.returncode, 1, compare.stderr)
            result = json.loads(compare.stdout)
            self.assertEqual(result['verdict'], 'FAIL_INCOMPLETE_SUPPORT')
            self.assertEqual(result['overlap_rmse'], 0.0)
            self.assertFalse(result['full_domain_eligible'])
            checks = result['preflight']['checks']
            self.assertEqual(checks['sample_support']['status'], 'PASS')
            self.assertEqual(checks['interval_support'], {'status': 'FAIL', 'length_coverage': 0.0})
            self.assertEqual(checks['interpolation_gap']['status'], 'FAIL')
            self.assertEqual(checks['interpolation_gap']['interior_reference_samples'], 0)

            intake = self.run_cli('audit', *args, '--declarations', metadata)
            self.assertEqual(intake.returncode, 1, intake.stderr)
            report = json.loads(intake.stdout)
            self.assertEqual(report['comparison_eligibility'], 'INELIGIBLE_SUPPORT')
            support = report['numeric_support']
            self.assertTrue(support['full_sample_support'])
            self.assertFalse(support['full_domain_eligible'])
            self.assertEqual(support['interval_length_coverage'], 0.0)
            self.assertEqual(support['interpolation_gap'], 'FAIL')
            self.assertEqual(support['interior_interpolated_reference_samples'], 0)
            self.assertIsNone(report['error_metrics'])

    def test_comparison_preflight(self):
        identity = dict(case='channel', station='x=1 m', coordinate='y from lower wall',
                        field='streamwise velocity', coordinate_unit='m', field_unit='m/s',
                        normalization='dimensional', averaging='steady', conditions='Re=100')
        with TemporaryDirectory() as directory:
            root = Path(directory)
            reference = root / 'ref.csv'
            computed = root / 'computed.csv'
            metadata = root / 'identity.json'
            reference.write_text('y,u\n0,0\n0.5,1\n1,2\n')
            computed.write_text('y,u\n0,0\n1,2\n')
            inputs = ('compare', str(reference), str(computed), '--preflight', str(metadata),
                      '--max-rmse', '0', '--json')
            cases = (
                (identity, ('--max-gap', '1'), 0, 'PASS', 'station', 'PASS'),
                (dict(identity, station='x=2 m'), (), 1, 'FAIL_COMPARISON_METADATA', 'station', 'FAIL'),
                (dict(identity, averaging=None), (), 2, 'NOT_EVALUABLE', 'averaging', 'UNKNOWN'),
                (identity, (), 2, 'NOT_EVALUABLE', 'interpolation_gap', 'UNKNOWN'),
                (identity, ('--max-gap', '0.9'), 1, 'FAIL_INCOMPLETE_SUPPORT', 'interpolation_gap', 'FAIL'),
                (dict(identity, coordinate_unit='mm'), ('--computed-coordinate-scale', '1'), 1,
                 'FAIL_COMPARISON_METADATA', 'coordinate_unit', 'FAIL'),
            )
            for definition, flags, code, verdict, check, status in cases:
                with self.subTest(verdict=verdict, check=check):
                    metadata.write_text(json.dumps({'reference': identity, 'computed': definition,
                                                    'reference_kind': 'analytic'}))
                    process = self.run_cli(*inputs, *flags)
                    self.assertEqual(process.returncode, code, process.stderr)
                    result = json.loads(process.stdout)
                    self.assertEqual(result['verdict'], verdict)
                    self.assertEqual(result['preflight']['checks'][check]['status'], status)
                    evidence = result['preflight']['validation_evidence']
                    self.assertEqual(evidence['experiment_uncertainty']['status'], 'NOT_APPLICABLE')
                    self.assertEqual(evidence['grid']['status'], 'UNKNOWN')
                    if verdict in ('FAIL_COMPARISON_METADATA', 'NOT_EVALUABLE'):
                        self.assertIsNone(result['overlap_rmse'])

            computed.write_text('y,u\n0,0\n500,1\n1000,2\n')
            metadata.write_text(json.dumps({'reference': identity,
                                            'computed': dict(identity, coordinate_unit='mm')}))
            converted = self.run_cli(*inputs, '--computed-coordinate-scale', '0.001')
            self.assertEqual(converted.returncode, 0, converted.stderr)
            checks = json.loads(converted.stdout)['preflight']['checks']
            self.assertEqual(checks['interpolation_gap']['status'], 'NOT_APPLICABLE')

    def test_audit_checks_zone_positions_and_explicit_units_before_scoring(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            ref, comp, labels = (root / name for name in ('ref.dat', 'comp.csv', 'labels.json'))
            ref.write_text('VARIABLES="y [m]","u [m/s]"\nZONE T="x=10 [mm]", I=2, F=POINT\n0 0\n1.001 1\n')
            comp.write_text('y [mm],u [m/s]\n0,0\n1001,1\n')
            frame = dict(axis='x', origin='leading edge', direction='downstream')
            reference = dict(case='a', station=dict(frame, value='10', unit='mm'), coordinate='y from wall',
                             field='streamwise velocity', normalization='dimensional', averaging='Favre',
                             conditions='configuration A')
            computed = dict(reference, station=dict(frame, value='0.01', unit='m'))
            args = ('audit', str(ref), str(comp), '--coordinate', 'y [m]', '--computed-coordinate', 'y [mm]',
                    '--field', 'u [m/s]', '--declarations', str(labels), '--json')
            for definitions, expected, exit_code in (
                (computed, 'ELIGIBLE_DESCRIPTIVE', 0),
                (dict(computed, station=dict(frame, value='0.01', unit='m', origin='inlet')),
                 'INELIGIBLE_IDENTITY', 1),
                (dict(computed, averaging='Reynolds'), 'INELIGIBLE_IDENTITY', 1),
                (dict(computed, normalization=None), 'UNKNOWN_IDENTITY', 2),
                (dict(computed, coordinate_unit='m'), 'INELIGIBLE_IDENTITY', 1),
            ):
                with self.subTest(definitions=definitions):
                    labels.write_text(json.dumps({'reference': reference, 'computed': definitions}))
                    process = self.run_cli(*args)
                    self.assertEqual(process.returncode, exit_code, process.stderr)
                    report = json.loads(process.stdout)
                    self.assertEqual(report['comparison_eligibility'], expected)
                    self.assertEqual(report['scientific_validation']['status'], 'NOT_ASSESSED')
                    self.assertEqual(report['error_metrics'], None if exit_code else
                                     {'overlap_mae': 0.0, 'overlap_rmse': 0.0})
                    if exit_code == 0:
                        self.assertEqual(report['numeric_support']['interpolation_gap'], 'NOT_APPLICABLE')
            ref.write_text(ref.read_text().replace('x=10 [mm]', 'x=20 [mm]'))
            labels.write_text(json.dumps({'reference': reference, 'computed': computed}))
            process = self.run_cli(*args)
            self.assertEqual(process.returncode, 1, process.stderr)
            report = json.loads(process.stdout)
            self.assertEqual(report['declaration_consistency']['checks']['station'], 'CONFLICT')
            self.assertEqual(report['numeric_support']['supported_reference_samples'], 2)
            self.assertIsNone(report['error_metrics'])

if __name__=='__main__':unittest.main()
