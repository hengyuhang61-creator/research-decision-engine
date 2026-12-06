import math
import tempfile
import tracemalloc
import unittest
from pathlib import Path
from cfd_profile_audit.core import Profile, ProfileError, audit, load_csv, sample, clamped_sample, scaled, validate_units
from cfd_profile_audit.cli import demo_profiles


class CoreTests(unittest.TestCase):
    def test_full_domain_eligible_and_pass_only_with_threshold(self):
        r=Profile((0,1,2),(0,1,2));c=Profile((0,2),(0,2))
        self.assertEqual(audit(r,c)['verdict'],'FULL_COVERAGE_NO_THRESHOLD')
        self.assertEqual(audit(r,c,max_rmse=0)['verdict'],'PASS')
        self.assertEqual(audit(r,Profile((0,2),(1,3)),max_rmse=0)['verdict'],'FAIL_RMSE')

    def test_plateau_clamped_zero_but_incomplete(self):
        ref,comp=demo_profiles()
        self.assertEqual(sum((clamped_sample(comp,x)-y)**2 for x,y in zip(ref.x,ref.values)),0)
        result=audit(ref,comp,max_rmse=0)
        self.assertEqual(result['supported_reference_samples'],13)
        self.assertAlmostEqual(result['sample_coverage'],13/21)
        self.assertEqual(result['interval_length_coverage'],12/20)
        self.assertEqual(result['verdict'],'FAIL_INCOMPLETE_SUPPORT')
        self.assertEqual(result['overlap_rmse'],0)
        self.assertFalse(result['full_domain_eligible'])

    def test_explicit_overlap_mode_never_full_domain_pass(self):
        ref,comp=demo_profiles()
        result=audit(ref,comp,mode='overlap',max_rmse=0)
        self.assertEqual(result['verdict'],'OVERLAP_ONLY')
        self.assertEqual(result['overlap_mae'],0)

    def test_no_intersection_is_not_evaluable(self):
        r=Profile((0,1),(0,1));c=Profile((3,4),(0,1))
        result=audit(r,c)
        self.assertEqual(result['verdict'],'NOT_EVALUABLE')
        self.assertIsNone(result['domain_intersection'])
        self.assertIsNone(result['overlap_rmse'])

    def test_max_gap_excludes_intermediate_points_but_not_nodes(self):
        r=Profile((0,1,2,3,4),(0,1,2,3,4))
        c=Profile((0,4),(0,4))
        result=audit(r,c,max_gap=2)
        self.assertEqual(result['supported_reference_samples'],2)
        self.assertEqual(result['interval_length_coverage'],0)
        self.assertIsNone(sample(c,1,max_gap=2))
        self.assertEqual(sample(c,4,max_gap=2),4)

    def test_matching_nodes_do_not_cover_an_excluded_interval(self):
        profile = Profile((0, 4), (0, 4))
        strict = audit(profile, profile, max_gap=2, max_rmse=0)
        self.assertTrue(strict['full_sample_support'])
        self.assertEqual(strict['sample_coverage'], 1.0)
        self.assertEqual(strict['overlap_rmse'], 0.0)
        self.assertEqual(strict['interval_length_coverage'], 0.0)
        self.assertFalse(strict['full_interval_support'])
        self.assertFalse(strict['full_domain_eligible'])
        self.assertEqual(strict['verdict'], 'FAIL_INCOMPLETE_SUPPORT')

        overlap = audit(profile, profile, mode='overlap', max_gap=2, max_rmse=0)
        self.assertEqual(overlap['verdict'], 'OVERLAP_ONLY')
        self.assertEqual(overlap['overlap_rmse'], 0.0)

    def test_gap_at_limit_covers_interval_and_outside_gaps_do_not_count(self):
        ref = Profile((0, 1, 4), (0, 1, 4))
        computed = Profile((-4, 0, 2, 4, 8), (-4, 0, 2, 4, 8))
        result = audit(ref, computed, max_gap=2, max_rmse=0)
        self.assertTrue(result['full_sample_support'])
        self.assertTrue(result['full_interval_support'])
        self.assertFalse(result['gap_excludes_reference_interval'])
        self.assertEqual(result['interval_length_coverage'], 1.0)
        self.assertEqual(result['verdict'], 'PASS')

    def test_decimal_gaps_at_limit_allow_interpolation_and_full_interval(self):
        for coordinates, midpoints in (
            ((0.1, 0.2, 0.3), (0.15, 0.25)),
            ((0.2, 0.3, 0.4), (0.25, 0.35)),
            ((1.0, 1.1, 1.2), (1.05, 1.15)),
        ):
            with self.subTest(coordinates=coordinates):
                computed = Profile(coordinates, coordinates)
                points = (coordinates[0], midpoints[0], coordinates[1], midpoints[1], coordinates[2])
                reference = Profile(points, points)
                for x in midpoints:
                    value = sample(computed, x, max_gap=0.1)
                    self.assertIsNotNone(value)
                    self.assertAlmostEqual(value, x)
                    self.assertIsNone(sample(computed, x, max_gap=0.0999))

                equal = audit(reference, computed, max_gap=0.1, max_rmse=1e-15)
                self.assertTrue(equal['full_sample_support'])
                self.assertTrue(equal['full_interval_support'])
                self.assertFalse(equal['gap_excludes_reference_interval'])
                self.assertEqual(equal['interval_length_coverage'], 1.0)
                self.assertEqual(equal['verdict'], 'PASS')

                tighter = audit(reference, computed, max_gap=0.0999, max_rmse=1e-15)
                self.assertEqual(tighter['supported_reference_samples'], 3)
                self.assertEqual(tighter['interval_length_coverage'], 0.0)
                self.assertTrue(tighter['gap_excludes_reference_interval'])
                self.assertEqual(tighter['verdict'], 'FAIL_INCOMPLETE_SUPPORT')

    def test_decimal_gap_can_exceed_cap_when_float_subtraction_equals_it(self):
        profile = Profile((0.2, 0.3), (0, 1))
        rounded_gap = 0.09999999999999998
        self.assertEqual(profile.x[1] - profile.x[0], rounded_gap)
        self.assertIsNone(sample(profile, 0.25, max_gap=rounded_gap))
        self.assertFalse(audit(profile, profile, max_gap=rounded_gap)['full_interval_support'])

    def test_interval_support_uses_geometry_when_lengths_round(self):
        coordinates = (-4.3, -2.2, 2.4, 3.0)
        profile = Profile(coordinates, coordinates)
        full = audit(profile, profile, max_rmse=0)
        self.assertEqual(full['interval_length_coverage'], 1.0)
        self.assertTrue(full['full_domain_eligible'])

        partial = audit(Profile((-1e16, 1.0), (0, 0)), Profile((-1e16, 0.0), (0, 0)))
        self.assertEqual(partial['interval_length_coverage'], 1.0)
        self.assertFalse(partial['full_interval_support'])

    def test_nonfinite_duplicate_unsorted(self):
        for xs in ((0,0),(1,0),(0,float('nan')),(0,float('inf'))):
            with self.assertRaises(ProfileError):Profile(xs,(1,1))
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'file.csv'
            p.write_text('x,u\n2,2\n0,0\n1,1\n')
            with self.assertRaises(ProfileError):load_csv(p,'x','u')
            self.assertEqual(load_csv(p,'x','u',sort=True).x,(0,1,2))
            p.write_text('x,u\n1,1\n1,2\n')
            with self.assertRaises(ProfileError):load_csv(p,'x','u',sort=True)
            p.write_text('x,u\n1,nan\n')
            with self.assertRaises(ProfileError):load_csv(p,'x','u')

    def test_load_csv_does_not_buffer_unused_columns(self):
        count = 1000
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'wide.csv'
            extra_cells = (',' + 'a' * 64) * 20
            with path.open('w', encoding='utf-8', newline='') as handle:
                handle.write(','.join(['x', 'u'] + [f'extra{i}' for i in range(20)]) + '\n')
                for i in range(count):
                    handle.write(f'{i},{i * 2}{extra_cells}\n')

            tracemalloc.start()
            try:
                profile = load_csv(path, 'x', 'u')
                _, peak = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()

        self.assertEqual(profile.x, tuple(range(count)))
        self.assertEqual(profile.values, tuple(2 * i for i in range(count)))
        self.assertLess(peak, 1024 * 1024)

    def test_units_and_scaling(self):
        with self.assertRaises(ProfileError):validate_units('mm','m',None,kind='coordinate')
        with self.assertRaises(ProfileError):validate_units('m',None,None,kind='coordinate')
        with self.assertRaises(ProfileError):scaled(Profile((1,2),(1,2)),-1)
        self.assertEqual(scaled(Profile((1,2),(1,2)),.001).x,(0.001,0.002))

    def test_equal_reference_singleton(self):
        ref = Profile((2,), (10,))
        computed = Profile((1, 2, 3), (7, 10, 13))
        result = audit(ref, computed, max_rmse=0)
        self.assertEqual(result['verdict'], 'FAIL_INCOMPLETE_SUPPORT')
        self.assertTrue(result['full_sample_support'])
        self.assertEqual(result['overlap_rmse'], 0.0)
        self.assertIsNone(result['interval_length_coverage'])
        self.assertFalse(result['full_interval_support'])
        self.assertFalse(result['full_domain_eligible'])
        self.assertEqual(audit(ref, computed, mode='overlap')['verdict'], 'OVERLAP_ONLY')

if __name__=='__main__':unittest.main()
