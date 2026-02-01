import Database from '@tauri-apps/plugin-sql';

let db: Database | null = null;

export async function getDb() {
    if (db) return db;
    // O nome do arquivo local do SQLite será 'velyza_local.db' e ficará na pasta de dados do App
    db = await Database.load('sqlite:velyza_local.db');
    return db; 
}

export async function initLocalDb() {
    const database = await getDb();

    // Cria a tabela local se ela não existir
    await database.execute(`
        CREATE TABLE IF NOT EXISTS processed_files(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        original_name TEXT NOT NULL,
        file_path TEXT NOT NULL,
        file_size INTEGER,
        processed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        status TEXT DEFAULT 'success'
        );
    `);

    console.log("Banco de Dados SQLite local inicializado com sucesso.");
}

export async function logProcessedFile(name: string, path: string, size: number) {
    const database = await getDb();
    await database.execute(
        'INSERT INTO processed_files (original_name, file_path, file_size) VALUES (($1, $2, $3)',
        [name, path, size]
    );
}

export async function getRecentFiles() {
    const database = await getDb();
    // Pega os últimos 30 arquivos
    return await database.select('SELECT * FROM processed_files ORDER BY processed_at DESC LIMIT 30');   
}