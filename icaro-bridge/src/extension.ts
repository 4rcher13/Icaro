import { randomUUID } from 'crypto';
import * as path from 'path';
import * as vscode from 'vscode';

let statusBarItem: vscode.StatusBarItem;
let outputChannel: vscode.OutputChannel;

export const DEFAULT_ENDPOINT = 'http://localhost:8000/context';
export const DEFAULT_IGNORED_PATTERNS = [
    '.env',
    '.env.*',
    '*.pem',
    '*.key',
    'id_rsa*',
    'id_ed25519*',
    '.npmrc',
    'secrets.*'
];

interface IcaroSelection {
    startLine: number;
    startCharacter: number;
    endLine: number;
    endCharacter: number;
    text: string;
}

interface DebouncedFn {
    (): void;
    cancel: () => void;
}

export function matchesPattern(fileName: string, pattern: string): boolean {
    const lowerName = fileName.toLowerCase();
    const lowerPattern = pattern.toLowerCase().trim();
    if (!lowerPattern) {
        return false;
    }

    const escaped = lowerPattern.replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*');
    return new RegExp(`^${escaped}$`).test(lowerName);
}

export function isSensitiveFileName(fileName: string, patterns: string[]): boolean {
    const baseName = path.basename(fileName);
    return patterns.some((pattern) => matchesPattern(baseName, pattern));
}

function isSensitiveDocument(document: vscode.TextDocument, patterns: string[]): boolean {
    return isSensitiveFileName(document.fileName || document.uri.path, patterns);
}

export function isLocalEndpoint(endpoint: string): boolean {
    try {
        const parsed = new URL(endpoint);
        const host = parsed.hostname.toLowerCase();
        return (
            (parsed.protocol === 'http:' || parsed.protocol === 'https:') &&
            (host === 'localhost' || host === '127.0.0.1' || host === '::1' || host === '[::1]')
        );
    } catch {
        return false;
    }
}

export function truncateContextContent(
    fullCode: string,
    selectionText: string,
    maxCodeLength: number
): { code: string; selectionText: string } {
    const safeLimit = Math.max(0, maxCodeLength);
    const boundedSelection =
        selectionText.length > safeLimit ? selectionText.slice(0, safeLimit) : selectionText;
    const remainingForCode = Math.max(0, safeLimit - boundedSelection.length);
    const boundedCode =
        fullCode.length > remainingForCode ? fullCode.slice(0, remainingForCode) : fullCode;

    return { code: boundedCode, selectionText: boundedSelection };
}

function debounce(fn: () => void, delay: number): DebouncedFn {
    let timeoutId: NodeJS.Timeout | undefined;

    const debounced = (() => {
        if (timeoutId) {
            clearTimeout(timeoutId);
        }
        timeoutId = setTimeout(() => {
            timeoutId = undefined;
            fn();
        }, delay);
    }) as DebouncedFn;

    debounced.cancel = () => {
        if (timeoutId) {
            clearTimeout(timeoutId);
            timeoutId = undefined;
        }
    };

    return debounced;
}

export function activate(context: vscode.ExtensionContext) {
    console.log('La extension "icaro-bridge" esta activa.');

    const windowId = randomUUID();
    let requestSequence = 0;
    const trustedNonLocalEndpoints = new Set<string>();
    const declinedNonLocalEndpoints = new Set<string>();

    outputChannel = vscode.window.createOutputChannel('Icaro');
    context.subscriptions.push(outputChannel);

    statusBarItem = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 100);
    statusBarItem.command = 'icaro.sendContext';
    statusBarItem.text = '$(pulse) Icaro: Inicializando';
    statusBarItem.tooltip = 'Conexion con Icaro Core';
    statusBarItem.show();
    context.subscriptions.push(statusBarItem);

    function nextSequence(): number {
        requestSequence += 1;
        return requestSequence;
    }

    async function resolveTrustedEndpoint(
        config: vscode.WorkspaceConfiguration,
        silent: boolean
    ): Promise<string | null> {
        const inspected = config.inspect<string>('endpoint');
        const candidate = inspected?.globalValue ?? inspected?.defaultValue ?? DEFAULT_ENDPOINT;

        if (isLocalEndpoint(candidate) || trustedNonLocalEndpoints.has(candidate)) {
            return candidate;
        }

        if (silent && declinedNonLocalEndpoints.has(candidate)) {
            return null;
        }

        const choice = await vscode.window.showWarningMessage(
            `Icaro Bridge esta configurado para enviar contexto a un endpoint no local: ${candidate}. ¿Confirmas confiar en este destino?`,
            { modal: false },
            'Confiar',
            'Cancelar'
        );

        if (choice === 'Confiar') {
            trustedNonLocalEndpoints.add(candidate);
            declinedNonLocalEndpoints.delete(candidate);
            return candidate;
        }

        declinedNonLocalEndpoints.add(candidate);
        statusBarItem.text = '$(shield) Icaro: Endpoint no local bloqueado';
        statusBarItem.tooltip = 'Se bloqueo el envio a un endpoint no local sin confirmacion.';
        statusBarItem.backgroundColor = new vscode.ThemeColor('statusBarItem.warningBackground');
        return null;
    }

    async function clearRemoteContext(
        endpoint: string,
        timeoutMs: number,
        sequence: number
    ): Promise<boolean> {
        try {
            const url = new URL(endpoint);
            url.searchParams.set('windowId', windowId);
            url.searchParams.set('sequence', String(sequence));

            const response = await fetch(url.toString(), {
                method: 'DELETE',
                signal: AbortSignal.timeout(timeoutMs)
            });

            if (!response.ok) {
                outputChannel.appendLine(
                    `[clearRemoteContext] Error HTTP ${response.status} al limpiar contexto remoto.`
                );
                return false;
            }
            return true;
        } catch (error: unknown) {
            const message = error instanceof Error ? error.message : String(error);
            outputChannel.appendLine(
                `[clearRemoteContext] No se pudo limpiar el contexto remoto: ${message}`
            );
            return false;
        }
    }

    async function sendContext(silent: boolean = true) {
        const config = vscode.workspace.getConfiguration('icaroBridge');
        const endpoint = await resolveTrustedEndpoint(config, silent);
        if (!endpoint) {
            return;
        }

        const timeoutMs = config.get<number>('timeoutMs', 2000);
        const maxCodeLength = config.get<number>('maxCodeLength', 20000);
        const ignoredPatterns = config.get<string[]>('ignoredFilePatterns', DEFAULT_IGNORED_PATTERNS);

        const editor = vscode.window.activeTextEditor;

        if (!editor) {
            const cleared = await clearRemoteContext(endpoint, timeoutMs, nextSequence());
            if (!silent) {
                vscode.window.showErrorMessage('No hay archivo activo en el editor.');
            }

            if (cleared) {
                statusBarItem.text = '$(circle-slash) Icaro: Sin archivo';
                statusBarItem.tooltip = 'Abre un archivo para sincronizarlo con Icaro Core';
                statusBarItem.backgroundColor = undefined;
            } else {
                statusBarItem.text = '$(warning) Icaro: No se pudo limpiar contexto';
                statusBarItem.tooltip = 'No se pudo borrar el contexto previo en Icaro Core';
                statusBarItem.backgroundColor = new vscode.ThemeColor('statusBarItem.warningBackground');
            }
            return;
        }

        const document = editor.document;
        if (document.uri.scheme !== 'file' && document.uri.scheme !== 'untitled') {
            const cleared = await clearRemoteContext(endpoint, timeoutMs, nextSequence());
            if (cleared) {
                statusBarItem.text = '$(circle-slash) Icaro: Documento no compatible';
                statusBarItem.tooltip = 'Este tipo de documento no se sincroniza con Icaro Core';
                statusBarItem.backgroundColor = undefined;
            } else {
                statusBarItem.text = '$(warning) Icaro: No se pudo limpiar contexto';
                statusBarItem.tooltip = 'No se pudo borrar el contexto previo en Icaro Core';
                statusBarItem.backgroundColor = new vscode.ThemeColor('statusBarItem.warningBackground');
            }
            return;
        }

        if (isSensitiveDocument(document, ignoredPatterns)) {
            const cleared = await clearRemoteContext(endpoint, timeoutMs, nextSequence());
            if (cleared) {
                statusBarItem.text = '$(shield) Icaro: Archivo protegido';
                statusBarItem.tooltip = 'Archivo excluido de sincronizacion por seguridad';
                statusBarItem.backgroundColor = undefined;
            } else {
                statusBarItem.text = '$(warning) Icaro: Error al limpiar archivo protegido';
                statusBarItem.tooltip = 'No se pudo borrar el contexto previo en Icaro Core';
                statusBarItem.backgroundColor = new vscode.ThemeColor('statusBarItem.warningBackground');
            }
            if (!silent) {
                vscode.window.showWarningMessage('Este archivo esta excluido de la sincronizacion con Icaro por seguridad.');
            }
            return;
        }

        const selection = editor.selection;
        const rawSelectionText = selection.isEmpty ? '' : document.getText(selection);
        const fullCode = document.getText();
        const { code, selectionText } = truncateContextContent(
            fullCode,
            rawSelectionText,
            maxCodeLength
        );

        let selectionData: IcaroSelection | null = null;
        if (!selection.isEmpty) {
            selectionData = {
                startLine: selection.start.line + 1,
                startCharacter: selection.start.character,
                endLine: selection.end.line + 1,
                endCharacter: selection.end.character,
                text: selectionText
            };
        }

        const payload = {
            fileName: document.fileName,
            language: document.languageId,
            code,
            selection: selectionData,
            timestamp: new Date().toISOString(),
            windowId,
            sequence: nextSequence()
        };

        try {
            const response = await fetch(endpoint, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(payload),
                signal: AbortSignal.timeout(timeoutMs)
            });

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }

            const data = await response.json();
            statusBarItem.text = '$(check) Icaro: Conectado';
            statusBarItem.tooltip = `Icaro sincronizado: ${document.fileName}\n(Click para forzar envio)`;
            statusBarItem.backgroundColor = undefined;

            if (!silent) {
                vscode.window.showInformationMessage('Contexto enviado correctamente a Icaro Core.');
                outputChannel.show();
                outputChannel.appendLine(JSON.stringify(data, null, 2));
            }
        } catch (error: unknown) {
            const message = error instanceof Error ? error.message : String(error);

            statusBarItem.text = '$(warning) Icaro: Desconectado';
            statusBarItem.tooltip = `Error conectando con Icaro Core: ${message}`;
            statusBarItem.backgroundColor = new vscode.ThemeColor('statusBarItem.warningBackground');

            if (!silent) {
                vscode.window.showErrorMessage('No se pudo conectar con Icaro Core. Asegurate de que el asistente este corriendo.');
            }
        }
    }

    const debouncedSendText = debounce(() => {
        void sendContext(true);
    }, 1200);
    const debouncedSendSelection = debounce(() => {
        void sendContext(true);
    }, 800);

    context.subscriptions.push({
        dispose: () => {
            debouncedSendText.cancel();
            debouncedSendSelection.cancel();
        }
    });

    void sendContext(true);

    const changeEditorSub = vscode.window.onDidChangeActiveTextEditor(() => {
        void sendContext(true);
    });
    context.subscriptions.push(changeEditorSub);

    const changeDocSub = vscode.workspace.onDidChangeTextDocument((event) => {
        const editor = vscode.window.activeTextEditor;

        if (editor && event.document === editor.document) {
            debouncedSendText();
        }
    });
    context.subscriptions.push(changeDocSub);

    const changeSelSub = vscode.window.onDidChangeTextEditorSelection((event) => {
        if (event.textEditor === vscode.window.activeTextEditor) {
            debouncedSendSelection();
        }
    });
    context.subscriptions.push(changeSelSub);

    const disposable = vscode.commands.registerCommand('icaro.sendContext', async () => {
        statusBarItem.text = '$(pulse) Icaro: Enviando...';
        await sendContext(false);
    });
    context.subscriptions.push(disposable);
}

export function deactivate() {
    if (statusBarItem) {
        statusBarItem.dispose();
    }
}
