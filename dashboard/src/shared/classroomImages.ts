export async function resizeNoteImage(file: File): Promise<{ blob: Blob; filename: string }> {
  if (file.size > 20 * 1024 * 1024) throw new Error("Choose images under 20 MB each.");
  if (file.type === "image/gif") {
    return { blob: file, filename: file.name || "diagram.gif" };
  }
  const bitmap = await createImageBitmap(file);
  try {
    const scale = Math.min(1, 1600 / Math.max(bitmap.width, bitmap.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(bitmap.width * scale));
    canvas.height = Math.max(1, Math.round(bitmap.height * scale));
    const context = canvas.getContext("2d");
    if (!context) throw new Error("Could not prepare image");
    context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise<Blob | null>(resolve => canvas.toBlob(resolve, "image/png"));
    if (!blob) throw new Error("Could not encode image");
    const stem = (file.name || "diagram").replace(/\.[^.]+$/, "");
    return { blob, filename: `${stem}.png` };
  } finally {
    bitmap.close();
  }
}

export async function classroomImages(images: File[]): Promise<Blob[]> {
  if (images.length > 6) throw new Error("Choose up to six classroom images.");
  const encoded: Blob[] = [];
  for (const file of images) {
    const { blob } = await resizeNoteImage(file);
    encoded.push(blob);
  }
  return encoded;
}

export function imageBase64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error("Could not read classroom image"));
    reader.onload = () => resolve(String(reader.result).split(",")[1]);
    reader.readAsDataURL(blob);
  });
}
