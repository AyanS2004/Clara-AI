/**
 * Clara AI - Visual Workflow Builder
 * Drag-and-drop workflow editor with n8n JSON import/export
 */

// State
let nodes = [];
let connections = [];
let selectedNode = null;
let draggedNode = null;
let connectingFrom = null;
let canvas = null;
let nodesContainer = null;
let connectionsSvg = null;
let canvasOffset = { x: 0, y: 0 };
let zoom = 1;
let nodeIdCounter = 0;

// Node type configurations
const nodeTypes = {
    webhook: {
        name: 'Webhook Trigger',
        icon: 'webhook',
        color: 'webhook',
        hasInput: false,
        hasOutput: true,
        config: [
            { key: 'path', label: 'Webhook Path', type: 'text', default: '/webhook' },
            { key: 'method', label: 'HTTP Method', type: 'select', options: ['GET', 'POST', 'PUT', 'DELETE'], default: 'POST' }
        ]
    },
    http: {
        name: 'HTTP Request',
        icon: 'globe',
        color: 'http',
        hasInput: true,
        hasOutput: true,
        config: [
            { key: 'url', label: 'URL', type: 'text', default: '' },
            { key: 'method', label: 'Method', type: 'select', options: ['GET', 'POST', 'PUT', 'DELETE', 'PATCH'], default: 'GET' },
            { key: 'headers', label: 'Headers (JSON)', type: 'textarea', default: '{}' },
            { key: 'body', label: 'Body (JSON)', type: 'textarea', default: '{}' }
        ]
    },
    code: {
        name: 'Code',
        icon: 'code-2',
        color: 'code',
        hasInput: true,
        hasOutput: true,
        config: [
            { key: 'language', label: 'Language', type: 'select', options: ['JavaScript', 'Python'], default: 'JavaScript' },
            { key: 'code', label: 'Code', type: 'textarea', default: '// Process data here\nreturn items;' }
        ]
    },
    condition: {
        name: 'Condition',
        icon: 'git-branch',
        color: 'condition',
        hasInput: true,
        hasOutput: true,
        config: [
            { key: 'field', label: 'Field to Check', type: 'text', default: '' },
            { key: 'operator', label: 'Operator', type: 'select', options: ['equals', 'not equals', 'contains', 'greater than', 'less than'], default: 'equals' },
            { key: 'value', label: 'Value', type: 'text', default: '' }
        ]
    },
    notification: {
        name: 'Notification',
        icon: 'bell',
        color: 'notification',
        hasInput: true,
        hasOutput: true,
        config: [
            { key: 'channel', label: 'Channel', type: 'select', options: ['Email', 'Slack', 'Webhook'], default: 'Email' },
            { key: 'recipient', label: 'Recipient', type: 'text', default: '' },
            { key: 'message', label: 'Message', type: 'textarea', default: '' }
        ]
    },
    task: {
        name: 'Create Task',
        icon: 'check-square',
        color: 'task',
        hasInput: true,
        hasOutput: true,
        config: [
            { key: 'title', label: 'Task Title', type: 'text', default: '' },
            { key: 'description', label: 'Description', type: 'textarea', default: '' },
            { key: 'assignee', label: 'Assignee', type: 'text', default: '' }
        ]
    }
};

// Initialize workflow builder
function initWorkflowBuilder() {
    canvas = document.getElementById('workflow-canvas');
    nodesContainer = document.getElementById('nodes-container');
    connectionsSvg = document.getElementById('connections-svg');

    if (!canvas || !nodesContainer || !connectionsSvg) {
        console.error('Required elements not found');
        return;
    }

    // Setup drag and drop from palette
    setupPaletteDragDrop();

    // Setup canvas events
    setupCanvasEvents();

    // Setup keyboard shortcuts
    setupKeyboardShortcuts();

    // Load existing workflow if any
    loadWorkflowFromStorage();

    // Update UI
    updateEmptyState();
    lucide.createIcons();
}

// Setup palette drag and drop
function setupPaletteDragDrop() {
    const paletteNodes = document.querySelectorAll('.palette-node');

    paletteNodes.forEach(node => {
        node.addEventListener('dragstart', (e) => {
            const nodeType = node.dataset.nodeType;
            e.dataTransfer.setData('nodeType', nodeType);
            e.dataTransfer.effectAllowed = 'copy';
            node.classList.add('dragging');
        });

        node.addEventListener('dragend', (e) => {
            node.classList.remove('dragging');
        });
    });

    // Canvas drop zone
    canvas.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.dataTransfer.dropEffect = 'copy';
    });

    canvas.addEventListener('drop', (e) => {
        e.preventDefault();
        const nodeType = e.dataTransfer.getData('nodeType');
        if (nodeType) {
            const rect = canvas.getBoundingClientRect();
            const x = (e.clientX - rect.left - canvasOffset.x) / zoom;
            const y = (e.clientY - rect.top - canvasOffset.y) / zoom;
            createNode(nodeType, x, y);
        }
    });
}

// Create a new node
function createNode(type, x, y, config = {}) {
    const typeConfig = nodeTypes[type];
    if (!typeConfig) return null;

    const id = `node_${++nodeIdCounter}`;
    const node = {
        id,
        type,
        x,
        y,
        config: { ...getDefaultConfig(type), ...config },
        name: config.name || typeConfig.name
    };

    nodes.push(node);
    renderNode(node);
    updateEmptyState();
    saveWorkflowToStorage();

    return node;
}

// Get default config for node type
function getDefaultConfig(type) {
    const typeConfig = nodeTypes[type];
    const config = {};
    typeConfig.config.forEach(c => {
        config[c.key] = c.default;
    });
    return config;
}

// Render a node to the canvas
function renderNode(node) {
    const typeConfig = nodeTypes[node.type];
    const nodeEl = document.createElement('div');
    nodeEl.className = `workflow-node node-${node.type}`;
    nodeEl.id = node.id;
    nodeEl.style.left = `${node.x}px`;
    nodeEl.style.top = `${node.y}px`;

    nodeEl.innerHTML = `
        <div class="node-header">
            <i data-lucide="${typeConfig.icon}" class="w-5 h-5"></i>
            <span>${node.name}</span>
        </div>
        <div class="node-body">
            <span class="text-xs">Click to configure</span>
        </div>
        ${typeConfig.hasInput ? '<div class="node-port input" data-port="input"></div>' : ''}
        ${typeConfig.hasOutput ? '<div class="node-port output" data-port="output"></div>' : ''}
    `;

    // Node drag events
    nodeEl.addEventListener('mousedown', (e) => {
        if (e.target.classList.contains('node-port')) return;
        startNodeDrag(e, node);
    });

    // Node selection
    nodeEl.addEventListener('click', (e) => {
        if (e.target.classList.contains('node-port')) return;
        selectNode(node);
    });

    // Port events
    const ports = nodeEl.querySelectorAll('.node-port');
    ports.forEach(port => {
        port.addEventListener('mousedown', (e) => {
            e.stopPropagation();
            startConnection(node, port.dataset.port);
        });

        port.addEventListener('mouseup', (e) => {
            e.stopPropagation();
            endConnection(node, port.dataset.port);
        });
    });

    nodesContainer.appendChild(nodeEl);
    lucide.createIcons();
}

// Start dragging a node
function startNodeDrag(e, node) {
    if (e.button !== 0) return;

    draggedNode = node;
    const nodeEl = document.getElementById(node.id);
    nodeEl.classList.add('dragging');

    const startX = e.clientX;
    const startY = e.clientY;
    const startNodeX = node.x;
    const startNodeY = node.y;

    const onMouseMove = (e) => {
        const dx = (e.clientX - startX) / zoom;
        const dy = (e.clientY - startY) / zoom;
        node.x = startNodeX + dx;
        node.y = startNodeY + dy;
        nodeEl.style.left = `${node.x}px`;
        nodeEl.style.top = `${node.y}px`;
        updateConnections();
    };

    const onMouseUp = () => {
        nodeEl.classList.remove('dragging');
        draggedNode = null;
        document.removeEventListener('mousemove', onMouseMove);
        document.removeEventListener('mouseup', onMouseUp);
        saveWorkflowToStorage();
    };

    document.addEventListener('mousemove', onMouseMove);
    document.addEventListener('mouseup', onMouseUp);
}

// Select a node
function selectNode(node) {
    // Deselect previous
    if (selectedNode) {
        const prevEl = document.getElementById(selectedNode.id);
        if (prevEl) prevEl.classList.remove('selected');
    }

    selectedNode = node;
    const nodeEl = document.getElementById(node.id);
    nodeEl.classList.add('selected');

    showConfigPanel(node);
}

// Show configuration panel
function showConfigPanel(node) {
    const panel = document.getElementById('config-panel');
    const content = document.getElementById('config-content');
    const typeConfig = nodeTypes[node.type];

    let html = `
        <div class="mb-4">
            <label class="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">Node Name</label>
            <input type="text" value="${node.name}" onchange="updateNodeName('${node.id}', this.value)"
                class="w-full px-3 py-2 rounded-lg bg-slate-100 dark:bg-slate-800 border border-slate-300 dark:border-slate-600 text-sm text-slate-900 dark:text-white focus:ring-2 focus:ring-primary-500">
        </div>
    `;

    typeConfig.config.forEach(cfg => {
        html += `<div class="mb-4">
            <label class="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">${cfg.label}</label>`;

        if (cfg.type === 'text') {
            html += `<input type="text" value="${node.config[cfg.key] || ''}"
                onchange="updateNodeConfig('${node.id}', '${cfg.key}', this.value)"
                class="w-full px-3 py-2 rounded-lg bg-slate-100 dark:bg-slate-800 border border-slate-300 dark:border-slate-600 text-sm text-slate-900 dark:text-white focus:ring-2 focus:ring-primary-500">`;
        } else if (cfg.type === 'select') {
            html += `<select onchange="updateNodeConfig('${node.id}', '${cfg.key}', this.value)"
                class="w-full px-3 py-2 rounded-lg bg-slate-100 dark:bg-slate-800 border border-slate-300 dark:border-slate-600 text-sm text-slate-900 dark:text-white focus:ring-2 focus:ring-primary-500">`;
            cfg.options.forEach(opt => {
                html += `<option value="${opt}" ${node.config[cfg.key] === opt ? 'selected' : ''}>${opt}</option>`;
            });
            html += `</select>`;
        } else if (cfg.type === 'textarea') {
            html += `<textarea rows="4" onchange="updateNodeConfig('${node.id}', '${cfg.key}', this.value)"
                class="w-full px-3 py-2 rounded-lg bg-slate-100 dark:bg-slate-800 border border-slate-300 dark:border-slate-600 text-sm font-mono text-slate-900 dark:text-white focus:ring-2 focus:ring-primary-500">${node.config[cfg.key] || ''}</textarea>`;
        }

        html += `</div>`;
    });

    html += `
        <div class="pt-4 border-t border-slate-200 dark:border-slate-700">
            <button onclick="deleteNode('${node.id}')" class="w-full px-4 py-2 rounded-lg bg-red-100 dark:bg-red-500/20 text-red-600 dark:text-red-400 font-medium hover:bg-red-200 dark:hover:bg-red-500/30 transition-colors flex items-center justify-center gap-2">
                <i data-lucide="trash-2" class="w-4 h-4"></i>
                Delete Node
            </button>
        </div>
    `;

    content.innerHTML = html;
    panel.classList.remove('hidden');
    lucide.createIcons();
}

// Close config panel
function closeConfigPanel() {
    const panel = document.getElementById('config-panel');
    panel.classList.add('hidden');

    if (selectedNode) {
        const nodeEl = document.getElementById(selectedNode.id);
        if (nodeEl) nodeEl.classList.remove('selected');
        selectedNode = null;
    }
}

// Update node name
function updateNodeName(nodeId, name) {
    const node = nodes.find(n => n.id === nodeId);
    if (node) {
        node.name = name;
        const nodeEl = document.getElementById(nodeId);
        nodeEl.querySelector('.node-header span').textContent = name;
        saveWorkflowToStorage();
    }
}

// Update node config
function updateNodeConfig(nodeId, key, value) {
    const node = nodes.find(n => n.id === nodeId);
    if (node) {
        node.config[key] = value;
        saveWorkflowToStorage();
    }
}

// Delete node
function deleteNode(nodeId) {
    const index = nodes.findIndex(n => n.id === nodeId);
    if (index > -1) {
        nodes.splice(index, 1);
        connections = connections.filter(c => c.from !== nodeId && c.to !== nodeId);
        document.getElementById(nodeId)?.remove();
        closeConfigPanel();
        updateConnections();
        updateEmptyState();
        saveWorkflowToStorage();
    }
}

// Connection handling
function startConnection(node, port) {
    if (port === 'output') {
        connectingFrom = { node, port };
        canvas.classList.add('connecting');
    }
}

function endConnection(node, port) {
    if (connectingFrom && port === 'input' && connectingFrom.node.id !== node.id) {
        // Check if connection already exists
        const exists = connections.some(c => c.from === connectingFrom.node.id && c.to === node.id);
        if (!exists) {
            connections.push({
                from: connectingFrom.node.id,
                to: node.id
            });
            updateConnections();
            saveWorkflowToStorage();
        }
    }
    connectingFrom = null;
    canvas.classList.remove('connecting');
}

// Update connection lines
function updateConnections() {
    connectionsSvg.innerHTML = '';

    connections.forEach(conn => {
        const fromEl = document.getElementById(conn.from);
        const toEl = document.getElementById(conn.to);

        if (!fromEl || !toEl) return;

        const fromPort = fromEl.querySelector('.node-port.output');
        const toPort = toEl.querySelector('.node-port.input');

        if (!fromPort || !toPort) return;

        const fromRect = fromPort.getBoundingClientRect();
        const toRect = toPort.getBoundingClientRect();
        const canvasRect = canvas.getBoundingClientRect();

        const x1 = fromRect.left + fromRect.width / 2 - canvasRect.left;
        const y1 = fromRect.top + fromRect.height / 2 - canvasRect.top;
        const x2 = toRect.left + toRect.width / 2 - canvasRect.left;
        const y2 = toRect.top + toRect.height / 2 - canvasRect.top;

        // Create bezier curve
        const dx = Math.abs(x2 - x1);
        const cpOffset = Math.min(dx * 0.5, 100);

        const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
        path.setAttribute('d', `M ${x1} ${y1} C ${x1 + cpOffset} ${y1}, ${x2 - cpOffset} ${y2}, ${x2} ${y2}`);
        path.setAttribute('class', 'connection-line');
        path.style.pointerEvents = 'stroke';

        path.addEventListener('click', () => {
            if (confirm('Delete this connection?')) {
                const idx = connections.findIndex(c => c.from === conn.from && c.to === conn.to);
                if (idx > -1) {
                    connections.splice(idx, 1);
                    updateConnections();
                    saveWorkflowToStorage();
                }
            }
        });

        connectionsSvg.appendChild(path);
    });
}

// Canvas events
function setupCanvasEvents() {
    canvas.addEventListener('click', (e) => {
        if (e.target === canvas || e.target === nodesContainer) {
            closeConfigPanel();
        }
    });
}

// Keyboard shortcuts
function setupKeyboardShortcuts() {
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Delete' || e.key === 'Backspace') {
            if (selectedNode && !document.activeElement.matches('input, textarea')) {
                deleteNode(selectedNode.id);
            }
        }
        if (e.key === 'Escape') {
            closeConfigPanel();
        }
    });
}

// Zoom functions
function zoomIn() {
    zoom = Math.min(zoom + 0.1, 2);
    applyZoom();
}

function zoomOut() {
    zoom = Math.max(zoom - 0.1, 0.5);
    applyZoom();
}

function resetZoom() {
    zoom = 1;
    canvasOffset = { x: 0, y: 0 };
    applyZoom();
}

function applyZoom() {
    nodesContainer.style.transform = `translate(${canvasOffset.x}px, ${canvasOffset.y}px) scale(${zoom})`;
    nodesContainer.style.transformOrigin = '0 0';
    updateConnections();
}

// Delete selected
function deleteSelected() {
    if (selectedNode) {
        deleteNode(selectedNode.id);
    }
}

// Duplicate selected
function duplicateSelected() {
    if (selectedNode) {
        const newNode = createNode(
            selectedNode.type,
            selectedNode.x + 50,
            selectedNode.y + 50,
            { ...selectedNode.config, name: selectedNode.name + ' (copy)' }
        );
    }
}

// Update empty state
function updateEmptyState() {
    const emptyState = document.getElementById('empty-state');
    if (emptyState) {
        emptyState.style.display = nodes.length === 0 ? 'flex' : 'none';
    }
}

// Storage
function saveWorkflowToStorage() {
    const workflow = { nodes, connections };
    localStorage.setItem('clara-workflow', JSON.stringify(workflow));
}

function loadWorkflowFromStorage() {
    const saved = localStorage.getItem('clara-workflow');
    if (saved) {
        try {
            const workflow = JSON.parse(saved);
            workflow.nodes.forEach(node => {
                nodeIdCounter = Math.max(nodeIdCounter, parseInt(node.id.split('_')[1]) || 0);
                nodes.push(node);
                renderNode(node);
            });
            connections = workflow.connections || [];
            setTimeout(updateConnections, 100);
        } catch (e) {
            console.error('Failed to load workflow:', e);
        }
    }
}

// Export workflow
function exportWorkflow() {
    const workflow = {
        name: 'Clara Workflow',
        nodes: nodes.map(n => ({
            id: n.id,
            type: n.type,
            name: n.name,
            position: [n.x, n.y],
            parameters: n.config
        })),
        connections: connections.reduce((acc, c) => {
            if (!acc[c.from]) acc[c.from] = { main: [[]] };
            acc[c.from].main[0].push({ node: c.to, type: 'main', index: 0 });
            return acc;
        }, {})
    };

    const blob = new Blob([JSON.stringify(workflow, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'clara-workflow.json';
    a.click();
    URL.revokeObjectURL(url);

    showToast('Workflow exported successfully', 'success');
}

// Import workflow
function importWorkflow() {
    document.getElementById('import-modal').classList.remove('hidden');
    document.getElementById('import-modal').classList.add('flex');
}

function closeImportModal() {
    document.getElementById('import-modal').classList.add('hidden');
    document.getElementById('import-modal').classList.remove('flex');
    document.getElementById('import-json').value = '';
}

function doImport() {
    const json = document.getElementById('import-json').value;
    try {
        const workflow = JSON.parse(json);

        // Clear existing
        nodes = [];
        connections = [];
        nodesContainer.innerHTML = '';
        connectionsSvg.innerHTML = '';
        nodeIdCounter = 0;

        // Import nodes
        if (workflow.nodes) {
            workflow.nodes.forEach(n => {
                const type = n.type?.toLowerCase() || 'code';
                if (nodeTypes[type]) {
                    const x = Array.isArray(n.position) ? n.position[0] : 100;
                    const y = Array.isArray(n.position) ? n.position[1] : 100;
                    createNode(type, x, y, { name: n.name, ...n.parameters });
                }
            });
        }

        // Import connections (simplified)
        if (workflow.connections) {
            Object.entries(workflow.connections).forEach(([fromId, conns]) => {
                if (conns.main) {
                    conns.main.flat().forEach(c => {
                        connections.push({ from: fromId, to: c.node });
                    });
                }
            });
            setTimeout(updateConnections, 100);
        }

        closeImportModal();
        showToast('Workflow imported successfully', 'success');
    } catch (e) {
        showToast('Invalid JSON format', 'danger');
    }
}

// Save workflow to server
async function saveWorkflow() {
    const workflow = {
        name: prompt('Workflow name:', 'My Workflow') || 'My Workflow',
        nodes: nodes.map(n => ({
            id: n.id,
            type: n.type,
            name: n.name,
            position: [n.x, n.y],
            parameters: n.config
        })),
        connections: connections
    };

    try {
        const res = await fetch('/api/workflows', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(workflow)
        });

        if (res.ok) {
            showToast('Workflow saved successfully', 'success');
        } else {
            throw new Error('Failed to save');
        }
    } catch (e) {
        showToast('Failed to save workflow: ' + e.message, 'danger');
    }
}

// Load template
function loadTemplate(templateName) {
    // Clear existing
    nodes = [];
    connections = [];
    nodesContainer.innerHTML = '';
    connectionsSvg.innerHTML = '';
    nodeIdCounter = 0;

    const templates = {
        'demo-to-v1': {
            nodes: [
                { type: 'webhook', x: 50, y: 100, config: { name: 'Receive Transcript', path: '/demo', method: 'POST' } },
                { type: 'code', x: 300, y: 100, config: { name: 'Extract Data', code: '// Extract account info\nconst data = items[0].json;\nreturn [{ json: data }];' } },
                { type: 'http', x: 550, y: 100, config: { name: 'Generate Agent', url: '/api/process', method: 'POST' } },
                { type: 'task', x: 800, y: 100, config: { name: 'Create Review Task', title: 'Review V1 Agent' } }
            ],
            connections: [
                { from: 'node_1', to: 'node_2' },
                { from: 'node_2', to: 'node_3' },
                { from: 'node_3', to: 'node_4' }
            ]
        },
        'onboarding-to-v2': {
            nodes: [
                { type: 'webhook', x: 50, y: 100, config: { name: 'Receive Onboarding', path: '/onboarding', method: 'POST' } },
                { type: 'code', x: 300, y: 100, config: { name: 'Match Account', code: '// Match with existing account\nreturn items;' } },
                { type: 'condition', x: 550, y: 100, config: { name: 'Has V1?', field: 'account.hasV1', operator: 'equals', value: 'true' } },
                { type: 'http', x: 800, y: 50, config: { name: 'Update Agent', url: '/api/update', method: 'PUT' } },
                { type: 'notification', x: 800, y: 200, config: { name: 'Alert: No V1', channel: 'Slack' } }
            ],
            connections: [
                { from: 'node_1', to: 'node_2' },
                { from: 'node_2', to: 'node_3' },
                { from: 'node_3', to: 'node_4' },
                { from: 'node_3', to: 'node_5' }
            ]
        },
        'batch-process': {
            nodes: [
                { type: 'webhook', x: 50, y: 150, config: { name: 'Start Batch', path: '/batch', method: 'POST' } },
                { type: 'code', x: 300, y: 150, config: { name: 'List Files', code: '// Get all transcript files\nreturn items;' } },
                { type: 'code', x: 550, y: 150, config: { name: 'Process Each', code: '// Process transcript\nreturn items;' } },
                { type: 'task', x: 800, y: 100, config: { name: 'Create Tasks' } },
                { type: 'notification', x: 800, y: 200, config: { name: 'Notify Complete' } }
            ],
            connections: [
                { from: 'node_1', to: 'node_2' },
                { from: 'node_2', to: 'node_3' },
                { from: 'node_3', to: 'node_4' },
                { from: 'node_3', to: 'node_5' }
            ]
        }
    };

    const template = templates[templateName];
    if (!template) {
        showToast('Template not found', 'danger');
        return;
    }

    // Create nodes
    template.nodes.forEach(n => {
        createNode(n.type, n.x, n.y, n.config);
    });

    // Create connections after a short delay to ensure nodes are rendered
    connections = template.connections;
    setTimeout(updateConnections, 100);

    showToast(`Loaded "${templateName}" template`, 'success');
}
