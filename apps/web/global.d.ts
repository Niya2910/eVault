/// <reference types="next" />

declare module "pdfjs-dist" {
  export interface PdfViewport {
    width: number;
    height: number;
  }
  export interface PdfRenderTask {
    promise: Promise<void>;
    cancel(): void;
  }
  export interface PdfPageProxy {
    getViewport(options: { scale: number }): PdfViewport;
    render(options: {
      canvasContext: CanvasRenderingContext2D;
      viewport: PdfViewport;
      transform?: number[];
    }): PdfRenderTask;
  }
  export interface PdfDocumentProxy {
    numPages: number;
    getPage(pageNumber: number): Promise<PdfPageProxy>;
    destroy(): Promise<void>;
  }
  export const GlobalWorkerOptions: { workerSrc: string };
  export function getDocument(input: { data: Blob | ArrayBuffer | Uint8Array }): {
    promise: Promise<PdfDocumentProxy>;
    destroy(): void;
  };
}