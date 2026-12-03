"""Unit tests for Sites & Databases V1 backend services and agent parsers."""

import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "server"))
sys.path.insert(0, os.path.join(ROOT, "agent"))

import security_auth
from fastapi import HTTPException
from services.site_db_service import (
    decrypt_db_password,
    encrypt_db_password,
    is_readonly_sql,
    map_webserver_to_systemd_unit,
    normalize_webserver_name,
    validate_vhost_config_path,
)
import agent_pantau


class TestSitesAndDbV1(unittest.TestCase):
    def test_rbac_permissions_registered(self):
        self.assertIn("can_manage_sites", security_auth.OPERATOR_PERMISSIONS)
        self.assertIn("can_manage_databases", security_auth.OPERATOR_PERMISSIONS)

    def test_db_password_encryption_roundtrip(self):
        secret = "Sup3rS3cret!@#DbPass"
        enc = encrypt_db_password(secret)
        self.assertIsNotNone(enc)
        self.assertNotIn(secret, enc)
        self.assertEqual(decrypt_db_password(enc), secret)
        # Tampered token must fail cleanly
        tampered = enc[:-4] + ("AAAA" if enc[-4:] != "AAAA" else "BBBB")
        self.assertIsNone(decrypt_db_password(tampered))

    def test_readonly_sql_detection(self):
        self.assertTrue(is_readonly_sql("SELECT * FROM users;"))
        self.assertTrue(is_readonly_sql("  show databases;"))
        self.assertTrue(is_readonly_sql("EXPLAIN SELECT 1"))
        self.assertFalse(is_readonly_sql("SELECT 1; DROP TABLE users;"))
        self.assertFalse(is_readonly_sql("DROP TABLE users;"))
        self.assertFalse(is_readonly_sql("INSERT INTO users VALUES (1);"))
        self.assertFalse(is_readonly_sql("UPDATE users SET name='x';"))

    def test_webserver_normalization_and_allowlist(self):
        self.assertEqual(normalize_webserver_name("nginx.service"), "nginx")
        self.assertEqual(normalize_webserver_name("caddy"), "caddy")
        self.assertEqual(map_webserver_to_systemd_unit("nginx-proxy"), "nginx")
        self.assertEqual(map_webserver_to_systemd_unit("openlitespeed"), "lsws")
        self.assertEqual(map_webserver_to_systemd_unit("caddy"), "caddy")
        with self.assertRaises(HTTPException):
            normalize_webserver_name("rm -rf /")

    def test_vhost_path_allowlist(self):
        self.assertEqual(validate_vhost_config_path("/etc/nginx/sites-enabled/default"), "/etc/nginx/sites-enabled/default")
        with self.assertRaises(HTTPException):
            validate_vhost_config_path("/etc/shadow")
        with self.assertRaises(HTTPException):
            validate_vhost_config_path("/etc/nginx/../../etc/passwd")

    def test_agent_vhost_parsers(self):
        nginx_conf = """
        server {
            listen 443 ssl;
            server_name app.example.com www.example.com;
            root /var/www/app/public;
        }
        """
        parsed_nx = agent_pantau._parse_nginx_vhosts("/etc/nginx/sites-enabled/app.conf", nginx_conf)
        self.assertEqual(len(parsed_nx), 1)
        self.assertEqual(parsed_nx[0]["app_name"], "app.example.com")
        self.assertEqual(parsed_nx[0]["site_url"], "https://app.example.com")
        self.assertEqual(parsed_nx[0]["root_path"], "/var/www/app/public")
        self.assertEqual(parsed_nx[0]["web_server"], "nginx")

        apache_conf = """
        <VirtualHost *:80>
            ServerName portal.local
            DocumentRoot /var/www/portal
        </VirtualHost>
        """
        parsed_ap = agent_pantau._parse_apache_vhosts("/etc/apache2/sites-enabled/portal.conf", apache_conf)
        self.assertEqual(len(parsed_ap), 1)
        self.assertEqual(parsed_ap[0]["site_url"], "http://portal.local")
        self.assertEqual(parsed_ap[0]["root_path"], "/var/www/portal")
        self.assertEqual(parsed_ap[0]["web_server"], "apache2")

        # Commented-out server blocks and listen 443 must be ignored
        commented_nx = """
        server {
            listen 80 default_server;
            # listen 443 ssl default_server;
            root /var/www/html;
            server_name _;
        }
        #server {
        #    server_name example.com;
        #    root /var/www/example.com;
        #}
        """
        parsed_c = agent_pantau._parse_nginx_vhosts("/etc/nginx/sites-enabled/default", commented_nx)
        self.assertEqual(len(parsed_c), 1)
        self.assertEqual(parsed_c[0]["site_url"], "http://default")

        caddy_conf = """
        app.example.org {
            reverse_proxy 127.0.0.1:8080
        }
        """
        parsed_cd = agent_pantau._parse_caddy_vhosts("/etc/caddy/Caddyfile", caddy_conf)
        self.assertEqual(len(parsed_cd), 1)
        self.assertEqual(parsed_cd[0]["site_url"], "https://app.example.org")
        self.assertEqual(parsed_cd[0]["upstream_target"], "127.0.0.1:8080")
        self.assertEqual(parsed_cd[0]["web_server"], "caddy")

    def test_agent_sql_ident_and_literal(self):
        self.assertEqual(agent_pantau._sql_ident("users_2026"), "`users_2026`")
        with self.assertRaises(ValueError):
            agent_pantau._sql_ident("users; DROP TABLE x")
        self.assertEqual(agent_pantau._sql_literal("O'Reilly"), "'O\\'Reilly'")
        self.assertEqual(agent_pantau._sql_literal(None), "NULL")


    def test_main_app_imports_cleanly(self):
        import main
        self.assertTrue(hasattr(main, "app"))

if __name__ == "__main__":
    unittest.main()
