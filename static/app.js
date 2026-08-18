/**
 * app.js - Product Image Finder Frontend Controller
 * Handles form interaction, API communication, live validation tracking,
 * 3-image grid rendering, inspection log drawer, and image modal lightbox.
 */

document.addEventListener('DOMContentLoaded', () => {
  // DOM Elements
  const form = document.getElementById('productSearchForm');
  const productNameInput = document.getElementById('productName');
  const modelNumberInput = document.getElementById('modelNumber');
  const specificationsInput = document.getElementById('specifications');
  const submitBtn = document.getElementById('submitBtn');
  const resetBtn = document.getElementById('resetBtn');
  const presetBtns = document.querySelectorAll('.preset-btn');

  const progressSection = document.getElementById('progressSection');
  const progressStageTitle = document.getElementById('progressStageTitle');
  const progressStageDesc = document.getElementById('progressStageDesc');
  const stepNodes = [
    document.getElementById('step1'),
    document.getElementById('step2'),
    document.getElementById('step3'),
    document.getElementById('step4'),
    document.getElementById('step5')
  ];

  const alertBanner = document.getElementById('alertBanner');
  const alertTitle = document.getElementById('alertTitle');
  const alertMessage = document.getElementById('alertMessage');
  const alertCloseBtn = document.getElementById('alertCloseBtn');

  const resultsSection = document.getElementById('resultsSection');
  const resultsCountBadge = document.getElementById('resultsCountBadge');
  const totalEvaluatedCount = document.getElementById('totalEvaluatedCount');
  const imageGrid = document.getElementById('imageGrid');
  const toggleLogBtn = document.getElementById('toggleLogBtn');

  const inspectionLogSection = document.getElementById('inspectionLogSection');
  const auditTableBody = document.getElementById('auditTableBody');
  const closeLogBtn = document.getElementById('closeLogBtn');

  const lightboxModal = document.getElementById('lightboxModal');
  const lightboxOverlay = document.getElementById('lightboxOverlay');
  const lightboxClose = document.getElementById('lightboxClose');
  const lightboxImg = document.getElementById('lightboxImg');
  const lightboxRes = document.getElementById('lightboxRes');
  const lightboxFormat = document.getElementById('lightboxFormat');
  const lightboxSize = document.getElementById('lightboxSize');
  const lightboxSourceLink = document.getElementById('lightboxSourceLink');

  let currentPresets = [];
  let progressInterval = null;

  // Preset product definitions
  const defaultPresets = [
    {
      name: "Sony WH-1000XM5 Wireless Headphones",
      model: "WH-1000XM5",
      specs: "Silver/Black, Active Noise Cancelling, 30-hour battery, Bluetooth 5.2"
    },
    {
      name: "Logitech MX Master 3S Wireless Mouse",
      model: "910-006561",
      specs: "Pale Grey / Graphite, 8K DPI sensor, Quiet clicks, MagSpeed scroll wheel, USB-C"
    },
    {
      name: "Canon EOS R50 Mirrorless Camera",
      model: "EOS R50",
      specs: "24.2 MP APS-C CMOS sensor, Dual Pixel CMOS AF II, 4K 30p video, RF mount"
    },
    {
      name: "Bose QuietComfort Ultra Headphones",
      model: "880066-0100",
      specs: "Black / White Smoke, Spatial Audio, CustomTune technology, 24-hour battery"
    },
    {
      name: "Apple iPhone 15 Pro",
      model: "A3106",
      specs: "Natural Titanium, 6.1-inch Super Retina XDR, A17 Pro chip, 48MP main camera"
    }
  ];

  // Initialize with the first preset
  function applyPreset(index) {
    presetBtns.forEach((btn, idx) => {
      btn.classList.toggle('active', idx === index);
    });
    const preset = defaultPresets[index];
    if (preset) {
      productNameInput.value = preset.name;
      modelNumberInput.value = preset.model;
      specificationsInput.value = preset.specs;
    }
  }

  presetBtns.forEach((btn, index) => {
    btn.addEventListener('click', () => applyPreset(index));
  });

  // Apply default first preset
  applyPreset(0);

  // Form Reset
  resetBtn.addEventListener('click', () => {
    productNameInput.value = '';
    modelNumberInput.value = '';
    specificationsInput.value = '';
    presetBtns.forEach(btn => btn.classList.remove('active'));
    hideAlert();
    resultsSection.classList.add('hidden');
    inspectionLogSection.classList.add('hidden');
    progressSection.classList.add('hidden');
    productNameInput.focus();
  });

  // Alert Notifications
  function showAlert(title, message, type = 'info') {
    alertBanner.className = `alert-banner ${type}`;
    alertTitle.textContent = title;
    alertMessage.textContent = message;
    alertBanner.classList.remove('hidden');
  }

  function hideAlert() {
    alertBanner.classList.add('hidden');
  }

  alertCloseBtn.addEventListener('click', hideAlert);

  // Progress Stepper Simulation
  function startProgressSteps() {
    progressSection.classList.remove('hidden');
    stepNodes.forEach(node => {
      node.classList.remove('active', 'passed');
    });
    stepNodes[0].classList.add('active');

    const stages = [
      { step: 0, title: "Formulating Search Queries...", desc: "Generating high-precision query variations with model & specs" },
      { step: 1, title: "Querying Web Repositories...", desc: "Gathering candidate images from DuckDuckGo and high-res indexes" },
      { step: 2, title: "Inspecting Image Resolutions...", desc: "Validating candidates strictly against the 1000 × 1000 px minimum" },
      { step: 3, title: "Scanning for Watermarks & PII...", desc: "Running corner gradient analysis and facial skin-chromaticity filters" },
      { step: 4, title: "Perceptual Deduplication & Final Match...", desc: "Computing 64-bit dHash Hamming distances to guarantee unique results" }
    ];

    let currentStage = 0;
    progressStageTitle.textContent = stages[0].title;
    progressStageDesc.textContent = stages[0].desc;

    progressInterval = setInterval(() => {
      if (currentStage < stages.length - 1) {
        stepNodes[currentStage].classList.remove('active');
        stepNodes[currentStage].classList.add('passed');
        currentStage++;
        stepNodes[currentStage].classList.add('active');
        progressStageTitle.textContent = stages[currentStage].title;
        progressStageDesc.textContent = stages[currentStage].desc;
      }
    }, 1800);
  }

  function finishProgressSteps() {
    clearInterval(progressInterval);
    stepNodes.forEach(node => {
      node.classList.remove('active');
      node.classList.add('passed');
    });
    setTimeout(() => {
      progressSection.classList.add('hidden');
    }, 400);
  }

  // Handle Form Submission
  form.addEventListener('submit', async (e) => {
    e.preventDefault();

    const productName = productNameInput.value.trim();
    const modelNumber = modelNumberInput.value.trim();
    const specifications = specificationsInput.value.trim();

    if (!productName) {
      showAlert("Input Required", "Please enter a product name to search.", "warning");
      productNameInput.focus();
      return;
    }

    hideAlert();
    resultsSection.classList.add('hidden');
    inspectionLogSection.classList.add('hidden');
    submitBtn.disabled = true;
    startProgressSteps();

    try {
      const response = await fetch('/api/search', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          productName,
          modelNumber,
          specifications
        })
      });

      const data = await response.json();
      finishProgressSteps();
      submitBtn.disabled = false;

      if (!response.ok) {
        showAlert("Search Failed", data.errorMessage || "An error occurred during image search.", "danger");
        return;
      }

      renderResults(data);
    } catch (err) {
      finishProgressSteps();
      submitBtn.disabled = false;
      showAlert("Connection Error", `Could not connect to the search server: ${err.message}`, "danger");
    }
  });

  // Render Image Results
  function renderResults(data) {
    const images = data.images || [];
    const totalEvaluated = data.totalCandidatesEvaluated || 0;
    const targetCount = data.targetCount || 3;

    totalEvaluatedCount.textContent = totalEvaluated;
    resultsCountBadge.textContent = `${images.length} / ${targetCount} Validated`;

    if (images.length === 0) {
      showAlert(
        "No Compliant Images Found",
        data.errorMessage || "None of the evaluated candidates met all 5 strict validation rules. Check the candidate log below for details.",
        "warning"
      );
      renderInspectionLog(data.inspectionLog || []);
      inspectionLogSection.classList.remove('hidden');
      return;
    }

    if (images.length < targetCount) {
      showAlert(
        "Partial Results Found",
        data.errorMessage || `Found ${images.length} of ${targetCount} images meeting the strict criteria. See the inspection log below for why other candidates were rejected.`,
        "warning"
      );
    } else {
      showAlert(
        "Validation Complete",
        `Successfully verified ${images.length} high-resolution (≥1000px), non-duplicate, watermark-free images for "${data.query.productName}".`,
        "info"
      );
    }

    imageGrid.innerHTML = '';

    images.forEach((img, idx) => {
      const card = document.createElement('div');
      card.className = 'image-card';
      
      // Fallback proxy URL if CORS blocks direct thumbnail loading
      const directUrl = img.imageUrl;
      const proxyUrl = `/api/proxy-image?url=${encodeURIComponent(directUrl)}`;

      card.innerHTML = `
        <div class="card-media-wrapper" data-index="${idx}">
          <span class="rank-badge">IMAGE #${img.rank}</span>
          <img 
            src="${directUrl}" 
            alt="${escapeHtml(img.title || 'Product Image')}" 
            class="card-img" 
            loading="lazy"
            onerror="if(!this.dataset.triedProxy){this.dataset.triedProxy='true';this.src='${proxyUrl}';}"
          />
          <button type="button" class="zoom-overlay-btn">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
              <circle cx="11" cy="11" r="8"></circle>
              <line x1="21" y1="21" x2="16.65" y2="16.65"></line>
              <line x1="11" y1="8" x2="11" y2="14"></line>
              <line x1="8" y1="11" x2="14" y2="11"></line>
            </svg>
            <span>Zoom</span>
          </button>
        </div>
        <div class="card-body">
          <div class="card-metric-row">
            <span class="resolution-pill" title="Verified image dimensions">
              ${img.resolution}
            </span>
            <span class="filesize-pill">${img.fileSizeFormatted}</span>
          </div>

          <ul class="card-checks-list">
            <li class="check-entry">
              <span class="check-name">
                <svg class="check-icon" viewBox="0 0 20 20" fill="currentColor"><path fill-rule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clip-rule="evenodd"/></svg>
                Min Resolution (≥ 1000px)
              </span>
              <span class="check-status-tag">PASS</span>
            </li>
            <li class="check-entry">
              <span class="check-name">
                <svg class="check-icon" viewBox="0 0 20 20" fill="currentColor"><path fill-rule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clip-rule="evenodd"/></svg>
                Perceptual Deduplication
              </span>
              <span class="check-status-tag">PASS</span>
            </li>
            <li class="check-entry">
              <span class="check-name">
                <svg class="check-icon" viewBox="0 0 20 20" fill="currentColor"><path fill-rule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clip-rule="evenodd"/></svg>
                Watermark Filter
              </span>
              <span class="check-status-tag">PASS</span>
            </li>
            <li class="check-entry">
              <span class="check-name">
                <svg class="check-icon" viewBox="0 0 20 20" fill="currentColor"><path fill-rule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clip-rule="evenodd"/></svg>
                Face & PII Filter
              </span>
              <span class="check-status-tag">PASS</span>
            </li>
            <li class="check-entry">
              <span class="check-name">
                <svg class="check-icon" viewBox="0 0 20 20" fill="currentColor"><path fill-rule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clip-rule="evenodd"/></svg>
                Product Correspondence
              </span>
              <span class="check-status-tag">PASS</span>
            </li>
          </ul>

          <div class="card-url-section">
            <div class="card-url-header">
              <span class="url-badge">Direct Image File URL</span>
              <button type="button" class="copy-url-btn" data-url="${escapeHtml(img.imageUrl)}" title="Copy Direct Image Link">
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                  <rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect>
                  <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>
                </svg>
                <span>Copy Link</span>
              </button>
            </div>
            <div class="card-url-box">
              <input type="text" readonly class="direct-url-input" value="${escapeHtml(img.imageUrl)}" title="${escapeHtml(img.imageUrl)}" />
              <a 
                href="${img.imageUrl}" 
                target="_blank" 
                rel="noopener noreferrer" 
                class="open-img-btn" 
                title="Open raw image file in new tab"
              >
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"></path>
                  <polyline points="15 3 21 3 21 9"></polyline>
                  <line x1="10" y1="14" x2="21" y2="3"></line>
                </svg>
                <span>Open</span>
              </a>
            </div>
          </div>
        </div>
      `;

      // Lightbox click trigger
      card.querySelector('.card-media-wrapper').addEventListener('click', () => {
        openLightbox(img);
      });

      // Direct URL input click auto-selects
      const urlInput = card.querySelector('.direct-url-input');
      urlInput.addEventListener('click', () => {
        urlInput.select();
      });

      // Copy button
      card.querySelector('.copy-url-btn').addEventListener('click', (ev) => {
        ev.stopPropagation();
        navigator.clipboard.writeText(img.imageUrl).then(() => {
          showAlert("Copied", "Direct Image URL copied to clipboard!", "info");
          setTimeout(hideAlert, 2500);
        });
      });

      imageGrid.appendChild(card);
    });

    resultsSection.classList.remove('hidden');
    renderInspectionLog(data.inspectionLog || []);

    // Smooth scroll to results
    resultsSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  // Render Inspection Log Table
  function renderInspectionLog(logs) {
    auditTableBody.innerHTML = '';
    logs.forEach(item => {
      const tr = document.createElement('tr');
      const statusBadge = item.isValid
        ? '<span class="status-badge-table passed">VALIDATED</span>'
        : `<span class="status-badge-table failed">REJECTED (${escapeHtml(item.failedStage || 'filter')})</span>`;

      tr.innerHTML = `
        <td><strong>#${item.candidateIndex}</strong></td>
        <td>${statusBadge}</td>
        <td><code>${escapeHtml(item.dimensions || 'N/A')}</code></td>
        <td>${escapeHtml(item.reason || '')}</td>
        <td><a href="${item.sourceUrl}" target="_blank" rel="noopener noreferrer" class="source-url-link">${truncateUrl(item.sourceUrl)}</a></td>
      `;
      auditTableBody.appendChild(tr);
    });
  }

  toggleLogBtn.addEventListener('click', () => {
    inspectionLogSection.classList.toggle('hidden');
    if (!inspectionLogSection.classList.contains('hidden')) {
      inspectionLogSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  });

  closeLogBtn.addEventListener('click', () => {
    inspectionLogSection.classList.add('hidden');
  });

  // Lightbox Modal
  function openLightbox(img) {
    lightboxImg.src = img.imageUrl;
    lightboxImg.onerror = () => {
      lightboxImg.src = `/api/proxy-image?url=${encodeURIComponent(img.imageUrl)}`;
    };
    lightboxRes.textContent = img.resolution;
    lightboxFormat.textContent = img.format || 'JPEG';
    lightboxSize.textContent = img.fileSizeFormatted || '';
    lightboxSourceLink.href = img.sourceUrl;
    lightboxModal.classList.remove('hidden');
  }

  function closeLightbox() {
    lightboxModal.classList.add('hidden');
    lightboxImg.src = '';
  }

  lightboxClose.addEventListener('click', closeLightbox);
  lightboxOverlay.addEventListener('click', closeLightbox);
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !lightboxModal.classList.contains('hidden')) {
      closeLightbox();
    }
  });

  // Helpers
  function truncateUrl(url) {
    try {
      const parsed = new URL(url);
      return parsed.hostname + (parsed.pathname.length > 18 ? parsed.pathname.substring(0, 18) + '...' : parsed.pathname);
    } catch {
      return url.length > 30 ? url.substring(0, 30) + '...' : url;
    }
  }

  function escapeHtml(str) {
    if (!str) return '';
    return str.replace(/&/g, '&amp;')
              .replace(/</g, '&lt;')
              .replace(/>/g, '&gt;')
              .replace(/"/g, '&quot;')
              .replace(/'/g, '&#039;');
  }
});
