export type DroppedFile = { file: File; relativeDir: string };

export function isJunkFileName(name: string): boolean {
  const n = name.toLowerCase();
  return n === '.ds_store' || n === 'thumbs.db' || n === 'desktop.ini' || n.startsWith('._');
}

export function dataTransferHasFiles(dt: Pick<DataTransfer, 'types'> | null): boolean {
  return Boolean(dt && Array.from(dt.types).includes('Files'));
}

function readAllDirectoryEntries(reader: FileSystemDirectoryReader): Promise<FileSystemEntry[]> {
  return new Promise((resolve, reject) => {
    const collected: FileSystemEntry[] = [];
    const consume = () => {
      reader.readEntries((batch) => {
        if (!batch.length) {
          resolve(collected);
          return;
        }
        collected.push(...batch);
        consume();
      }, reject);
    };
    consume();
  });
}

function fileFromEntry(entry: FileSystemFileEntry): Promise<File> {
  return new Promise((resolve, reject) => entry.file(resolve, reject));
}

async function walkFileSystemEntry(entry: FileSystemEntry, prefix: string): Promise<DroppedFile[]> {
  if (entry.isFile) {
    const file = await fileFromEntry(entry as FileSystemFileEntry);
    if (isJunkFileName(file.name)) return [];
    return [{ file, relativeDir: prefix }];
  }
  if (entry.isDirectory) {
    const nextPrefix = `${prefix}${entry.name}/`;
    const children = await readAllDirectoryEntries((entry as FileSystemDirectoryEntry).createReader());
    const nested = await Promise.all(children.map((child) => walkFileSystemEntry(child, nextPrefix)));
    return nested.flat();
  }
  return [];
}

export async function collectDroppedFiles(dt: DataTransfer): Promise<DroppedFile[]> {
  const items = Array.from(dt.items || []).filter((item) => item.kind === 'file');
  const entries = items
    .map((item) => item.webkitGetAsEntry?.() ?? null)
    .filter((entry): entry is FileSystemEntry => Boolean(entry));

  if (entries.length && entries.some((entry) => entry.isDirectory)) {
    const nested = await Promise.all(entries.map((entry) => walkFileSystemEntry(entry, '')));
    return nested.flat();
  }

  return Array.from(dt.files)
    .filter((file) => !isJunkFileName(file.name))
    .map((file) => ({ file, relativeDir: '' }));
}
