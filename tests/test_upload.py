import argparse
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from staffeli_nt import upload
from staffeli_nt.vas import GradingSheet, Student


class UploadTest(unittest.TestCase):
    def test_live_grade_still_targets_the_canvas_submission(self):
        submission = Mock(user_id=42, submission_comments=[])
        with upload.con.console.capture() as output:
            upload.grade(submission, 7, 'Good work', dry_run=False, student_name='Sam')

        self.assertIn('Setting grade to 7 for Sam (user_id: 42)', output.get())
        submission.upload_comment.assert_called_once()
        submission.edit.assert_called_once_with(submission={'posted_grade': 7})

    def test_dry_run_identifies_each_member_of_a_group(self):
        students = [Student(1, 'Alice', 'abc123'), Student(2, 'Bob [red]', 'xyz123')]
        sheet = GradingSheet('group', [], students)
        template = Mock(tasks=[], passing_points=None)
        assignment = Mock()
        assignment.get_submission.side_effect = lambda uid, **kw: Mock(
            user_id=uid, submission_comments=[]
        )

        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(upload, 'load_meta_or_exit') as meta,
            patch.object(upload, 'load_template_or_exit', return_value=template),
            patch.object(upload, 'load_gradingsheet', return_value=(folder, sheet)),
            patch.object(upload, 'Canvas') as canvas,
            upload.con.console.capture() as output,
        ):
            Path(folder, 'grade.yml').touch()
            meta.return_value.assignment.section = None
            canvas.return_value.get_course.return_value.get_assignment.return_value = assignment
            parser = argparse.ArgumentParser()
            upload.add_subparser(parser.add_subparsers())
            args = parser.parse_args(['upload', 'template.yml', folder])
            upload.main('', '', args)

        lines = [line for line in output.get().splitlines() if 'Would set grade' in line]
        self.assertEqual(len(lines), 2)
        self.assertIn('Alice', lines[0])
        self.assertIn('Bob [red]', lines[1])
