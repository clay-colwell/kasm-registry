#!/usr/bin/env python3
"""Run in a disposable Forescout container; uses dummy credentials/temp HOME."""
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile

HELPER = '/usr/local/bin/import-browser-passwords'


def main():
    with tempfile.TemporaryDirectory(prefix='password-import-test-') as tmp:
        home = Path(tmp)
        source = home / '.config/forescout/browser-passwords.csv'
        source.parent.mkdir(parents=True)
        template = Path('/home/kasm-default-profile/.config/forescout/browser-passwords.csv')
        assert not template.exists(), 'Use a disposable container without mapped credentials'
        template.parent.mkdir(parents=True, exist_ok=True)
        profile = home / '.config/chromium'
        env = dict(os.environ, HOME=tmp)

        def run(expected):
            subprocess.run(['/usr/local/bin/stage-browser-passwords'], env=env, check=True,
                           capture_output=True, text=True)
            result = subprocess.run([HELPER], env=env, capture_output=True, text=True, timeout=65)
            assert result.returncode == expected, result.stdout + result.stderr
            assert 'dummy-password' not in result.stdout + result.stderr
            assert not source.exists() and not template.exists(), 'CSV copies were not deleted'
            return result

        def rows():
            with sqlite3.connect(profile / 'Default/Login Data') as conn:
                return conn.execute('select origin_url, username_value, password_value from logins').fetchall()

        def supply(password='dummy-password'):
            source.write_text('url,username,password\nhttps://csv-import.invalid,probe-user,' + password + '\n')

        run(0)
        assert not profile.exists(), 'Missing CSV started the browser'
        supply()
        run(0)
        first = rows()
        assert len(first) == 1 and first[0][:2] == ('https://csv-import.invalid/', 'probe-user')
        assert first[0][2]
        assert not os.path.lexists(profile / 'SingletonLock'), 'Importer left browser locked'
        supply()
        run(0)
        assert rows() == first
        supply('dummy-password-changed')
        run(0)
        assert rows() != first
        template.write_text('url,username,password\nhttps://csv-import.invalid,probe-user,template-password\n')
        template.chmod(0o444)
        supply('stale-user-copy')
        source.chmod(0o444)
        run(0)
        template_result = rows()
        template.write_text('url,username,password\nhttps://csv-import.invalid,probe-user,template-password\n')
        run(0)  # Persistent profile: template exists, no copied CSV.
        assert rows() == template_result
        template.write_text('invalid,headers\na,b\n')
        supply()
        run(1)  # Invalid template still consumes both copies.
        source.write_text('invalid,headers\na,b\n')
        run(1)
        lock = profile / 'SingletonLock'
        lock.symlink_to('test-host-999999')
        supply()
        run(1)
        assert lock.is_symlink(), 'Importer altered another browser lock'
        lock.unlink()
        # Confirm no child Chromium using our test profile survived cleanup.
        for cmdline in Path('/proc').glob('[0-9]*/cmdline'):
            try:
                assert ('--user-data-dir=' + str(profile)).encode() not in cmdline.read_bytes()
            except (FileNotFoundError, PermissionError, ProcessLookupError):
                pass
        print('PASS: absent CSV, startup import, reimport, password update, deletion on success/invalid CSV/locked profile, browser cleanup')


if __name__ == '__main__':
    main()
