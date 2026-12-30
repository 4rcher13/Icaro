import * as assert from 'assert';
import * as vscode from 'vscode';
import {
	DEFAULT_IGNORED_PATTERNS,
	isLocalEndpoint,
	isSensitiveFileName,
	truncateContextContent,
} from '../extension';

suite('Extension Test Suite', () => {
	vscode.window.showInformationMessage('Start all tests.');

	test('Sensitive files are excluded by default patterns', () => {
		const sensitive = [
			'/home/user/project/.env',
			'/home/user/project/.env.local',
			'/home/user/.ssh/id_rsa',
			'/home/user/.ssh/id_ed25519',
			'/home/user/.ssh/id_ed25519_work',
			'/home/user/project/.npmrc',
			'/home/user/project/server.key',
			'/home/user/project/cert.pem',
			'/home/user/project/secrets.json',
		];

		for (const filePath of sensitive) {
			assert.strictEqual(
				isSensitiveFileName(filePath, DEFAULT_IGNORED_PATTERNS),
				true,
				`Expected sensitive file to be excluded: ${filePath}`
			);
		}
	});

	test('Ordinary files are not excluded by default patterns', () => {
		const normal = [
			'/home/user/project/src/main.py',
			'/home/user/project/src/extension.ts',
			'/home/user/project/README.md',
			'/home/user/project/package.json',
		];

		for (const filePath of normal) {
			assert.strictEqual(
				isSensitiveFileName(filePath, DEFAULT_IGNORED_PATTERNS),
				false,
				`Expected ordinary file to be allowed: ${filePath}`
			);
		}
	});

	test('isLocalEndpoint only allows loopback URLs', () => {
		assert.strictEqual(isLocalEndpoint('http://localhost:8000/context'), true);
		assert.strictEqual(isLocalEndpoint('http://127.0.0.1:8000/context'), true);
		assert.strictEqual(isLocalEndpoint('http://[::1]:8000/context'), true);
		assert.strictEqual(isLocalEndpoint('https://evil.example.com/context'), false);
		assert.strictEqual(isLocalEndpoint('file:///etc/passwd'), false);
		assert.strictEqual(isLocalEndpoint('not-a-url'), false);
	});

	test('truncateContextContent bounds combined selection and code length', () => {
		const result = truncateContextContent('a'.repeat(100), 'b'.repeat(80), 100);
		assert.strictEqual(result.selectionText.length, 80);
		assert.strictEqual(result.code.length, 20);

		const over = truncateContextContent('a'.repeat(100), 'b'.repeat(150), 100);
		assert.strictEqual(over.selectionText.length, 100);
		assert.strictEqual(over.code.length, 0);
	});
});
