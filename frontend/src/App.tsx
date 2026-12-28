import React from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { Footer } from './components/Footer';
import { Navbar } from './components/Navbar';
import { AuthProvider } from './context/AuthContext';
import { ThemeProvider } from './context/ThemeContext';
import { CategoryPage } from './pages/CategoryPage';
import { HelpPage } from './pages/HelpPage';
import { HomePage } from './pages/HomePage';
import { LegalPage } from './pages/LegalPage';
import { MyFilesPage } from './pages/MyFilesPage';
import {
  ExtractPagesPage,
  MergePdfPage,
  OrganizePdfPage,
  RemovePagesPage,
  ScanToPdfPage,
  SplitPdfPage,
} from './pages/tools/OrganizeToolPages';
import { CompressPdfPage, OcrPdfPage, RepairPdfPage } from './pages/tools/OptimizeToolPages';
import {
  ExcelToPdfPage,
  HtmlToPdfPage,
  JpgToPdfPage,
  PptToPdfPage,
  WordToPdfPage,
} from './pages/tools/ConvertToPdfPages';
import {
  PdfToExcelPage,
  PdfToJpgPage,
  PdfToPdfaPage,
  PdfToPptPage,
  PdfToWordPage,
} from './pages/tools/ConvertFromPdfPages';
import {
  CropPdfPage,
  EditPdfPage,
  PageNumbersPage,
  PdfFormsPage,
  RotatePdfPage,
  WatermarkPdfPage,
} from './pages/tools/EditToolPages';
import {
  ComparePdfPage,
  ProtectPdfPage,
  RedactPdfPage,
  SignPdfPage,
  UnlockPdfPage,
} from './pages/tools/SecurityToolPages';
import { PdfToMarkdownPage, SummarizePdfPage, TranslatePdfPage } from './pages/tools/AiToolPages';
import {
  ExtractImagesPage,
  ImageCompressPage,
  ImageConvertPage,
  ImageCropPage,
  ImageResizePage,
} from './pages/tools/ImageToolPages';

export const App: React.FC = () => {
  return (
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <div className="flex min-h-screen flex-col">
            <Navbar />
            <main className="flex-1">
              <Routes>
                <Route path="/" element={<HomePage />} />
                <Route path="/category/:category" element={<CategoryPage />} />
                <Route path="/my-files" element={<MyFilesPage />} />
                <Route path="/help" element={<HelpPage />} />
                <Route path="/privacy" element={<LegalPage type="privacy" />} />
                <Route path="/terms" element={<LegalPage type="terms" />} />
                <Route path="/contact" element={<LegalPage type="contact" />} />

                {/* Organize */}
                <Route path="/tools/merge" element={<MergePdfPage />} />
                <Route path="/tools/split" element={<SplitPdfPage />} />
                <Route path="/tools/remove-pages" element={<RemovePagesPage />} />
                <Route path="/tools/extract-pages" element={<ExtractPagesPage />} />
                <Route path="/tools/organize" element={<OrganizePdfPage />} />
                <Route path="/tools/scan-to-pdf" element={<ScanToPdfPage />} />

                {/* Optimize */}
                <Route path="/tools/compress" element={<CompressPdfPage />} />
                <Route path="/tools/repair" element={<RepairPdfPage />} />
                <Route path="/tools/ocr" element={<OcrPdfPage />} />

                {/* Convert to PDF */}
                <Route path="/tools/jpg-to-pdf" element={<JpgToPdfPage />} />
                <Route path="/tools/word-to-pdf" element={<WordToPdfPage />} />
                <Route path="/tools/ppt-to-pdf" element={<PptToPdfPage />} />
                <Route path="/tools/excel-to-pdf" element={<ExcelToPdfPage />} />
                <Route path="/tools/html-to-pdf" element={<HtmlToPdfPage />} />

                {/* Convert from PDF */}
                <Route path="/tools/pdf-to-jpg" element={<PdfToJpgPage />} />
                <Route path="/tools/pdf-to-word" element={<PdfToWordPage />} />
                <Route path="/tools/pdf-to-ppt" element={<PdfToPptPage />} />
                <Route path="/tools/pdf-to-excel" element={<PdfToExcelPage />} />
                <Route path="/tools/pdf-to-pdfa" element={<PdfToPdfaPage />} />

                {/* Edit */}
                <Route path="/tools/rotate" element={<RotatePdfPage />} />
                <Route path="/tools/page-numbers" element={<PageNumbersPage />} />
                <Route path="/tools/watermark" element={<WatermarkPdfPage />} />
                <Route path="/tools/crop" element={<CropPdfPage />} />
                <Route path="/tools/edit" element={<EditPdfPage />} />
                <Route path="/tools/forms" element={<PdfFormsPage />} />

                {/* Security */}
                <Route path="/tools/protect" element={<ProtectPdfPage />} />
                <Route path="/tools/unlock" element={<UnlockPdfPage />} />
                <Route path="/tools/sign" element={<SignPdfPage />} />
                <Route path="/tools/redact" element={<RedactPdfPage />} />
                <Route path="/tools/compare" element={<ComparePdfPage />} />

                {/* Intelligence */}
                <Route path="/tools/summarize" element={<SummarizePdfPage />} />
                <Route path="/tools/translate" element={<TranslatePdfPage />} />
                <Route path="/tools/to-markdown" element={<PdfToMarkdownPage />} />

                {/* Image Utilities */}
                <Route path="/tools/image-compress" element={<ImageCompressPage />} />
                <Route path="/tools/image-convert" element={<ImageConvertPage />} />
                <Route path="/tools/image-resize" element={<ImageResizePage />} />
                <Route path="/tools/image-crop" element={<ImageCropPage />} />
                <Route path="/tools/extract-images" element={<ExtractImagesPage />} />

                <Route path="*" element={<HomePage />} />
              </Routes>
            </main>
            <Footer />
          </div>
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  );
};

export default App;

