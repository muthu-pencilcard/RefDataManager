const { useState, useEffect, useRef } = React;
const { Upload, Save, Trash2, Edit, Plus, GitBranch, Send, FileText, Zap, Database, CheckCircle, AlertCircle, Clock, Search, Filter, Tag } = lucide;

const API_BASE = 'https://api.anthropic.com/v1/messages'; // Note: Client-side calls to Anthropic require a proxy or will fail CORS/Security. This is per requirements doc.

class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    console.error('Dashboard error:', error, errorInfo);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="p-8 bg-red-50 border border-red-200 rounded-lg">
          <h2 className="text-xl font-bold text-red-800 mb-2">⚠️ Something went wrong</h2>
          <p className="text-red-700">{this.state.error?.message}</p>
          <button
            onClick={() => {
              this.setState({ hasError: false, error: null });
              window.location.reload();
            }}
            className="mt-4 px-4 py-2 bg-red-600 text-white rounded hover:bg-red-700"
          >
            Reload Dashboard
          </button>
        </div>
      );
    }

    return this.props.children;
  }
}

const RefDataAdminDashboard = () => {
  const [activeTab, setActiveTab] = useState('browse');
  const [refData, setRefData] = useState([]);
  const [filteredData, setFilteredData] = useState([]);
  const [selectedItem, setSelectedItem] = useState(null);
  const [editMode, setEditMode] = useState(false);
  const [isAdding, setIsAdding] = useState(false);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [prompt, setPrompt] = useState('');
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState(null);
  const [pendingChanges, setPendingChanges] = useState([]);
  const [selectedApp, setSelectedApp] = useState('App1');
  const [selectedEnv, setSelectedEnv] = useState('Dev');
  const [selectedItems, setSelectedItems] = useState(new Set());

  // Wizard State
  const [wizardStep, setWizardStep] = useState(1);
  const [wizardData, setWizardData] = useState({
    category: 'trivia',
    country: 'global',
    items: ''
  });

  // Context Metadata State
  const [contextData, setContextData] = useState({
    pk: '',
    sk: '',
    files: []
  });

  const fileInputRef = useRef(null);

  // Load data from storage
  useEffect(() => {
    loadRefData();
    loadPendingChanges();
  }, []);

  // Filter data when search or category changes
  useEffect(() => {
    filterData();
  }, [searchTerm, categoryFilter, refData]);

  const loadRefData = async () => {
    try {
      const result = await window.storage.get('ref_data', true);
      if (result && result.value) {
        const data = JSON.parse(result.value);
        setRefData(data);
      }
    } catch (error) {
      console.log('No existing data, starting fresh');
      setRefData([]);
    }
  };

  const loadPendingChanges = async () => {
    try {
      const result = await window.storage.get('pending_changes', false);
      if (result && result.value) {
        setPendingChanges(JSON.parse(result.value));
      }
    } catch (error) {
      setPendingChanges([]);
    }
  };

  const saveRefData = async (data) => {
    await window.storage.set('ref_data', JSON.stringify(data), true);
    setRefData(data);
  };

  const savePendingChanges = async (changes) => {
    await window.storage.set('pending_changes', JSON.stringify(changes), false);
    setPendingChanges(changes);
  };

  const handleFileUpload = (event) => {
    const file = event.target.files[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = (e) => {
      try {
        const data = JSON.parse(e.target.result);
        if (Array.isArray(data)) {
          saveRefData(data);
          showMessage(`Loaded ${data.length} items from file`, 'success');
        } else {
          showMessage('Invalid file format: Expected JSON array', 'error');
        }
      } catch (error) {
        showMessage('Error parsing JSON file', 'error');
      }
    };
    reader.readAsText(file);
  };

  const handleExportData = () => {
    const dataStr = JSON.stringify(refData, null, 2);
    const dataBlob = new Blob([dataStr], { type: 'application/json' });
    const url = URL.createObjectURL(dataBlob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `ref_data_${selectedApp}_${selectedEnv}_${new Date().toISOString().split('T')[0]}.json`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
    showMessage('Data exported successfully', 'success');
  };

  const handleTriggerQuestionGeneration = async () => {
    if (pendingChanges.length === 0) {
      showMessage('No pending changes to process', 'error');
      return;
    }

    setLoading(true);
    try {
      // Save current delta file for Python script to pick up
      const deltaData = pendingChanges.filter(c => c.type !== 'add_file')
        .flatMap(c => c.items || [c.item]);

      // Download delta file that Python script can process
      const dataStr = JSON.stringify(deltaData, null, 2);
      const dataBlob = new Blob([dataStr], { type: 'application/json' });
      const url = URL.createObjectURL(dataBlob);
      const link = document.createElement('a');
      link.href = url;
      link.download = 'ref_data_delta.json';
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(url);

      showMessage(
        'Delta file downloaded. Run: python enhanced_trivia_generator.py amplify_outputs.dart',
        'success'
      );
    } catch (error) {
      showMessage('Error preparing delta file: ' + error.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleContextFileUpload = (event) => {
    const files = Array.from(event.target.files);
    if (!files.length) return;

    if (!contextData.pk || !contextData.sk) {
      showMessage('Please select or enter PK and SK first', 'error');
      return;
    }

    // Validate file types
    const validExtensions = ['.pdf', '.doc', '.docx', '.txt', '.md', '.epub'];
    const invalidFiles = files.filter(file => {
      const ext = '.' + file.name.split('.').pop().toLowerCase();
      return !validExtensions.includes(ext);
    });

    if (invalidFiles.length > 0) {
      showMessage(
        `Invalid file types: ${invalidFiles.map(f => f.name).join(', ')}`,
        'error'
      );
      return;
    }

    const newFiles = files.map(file => ({
      name: file.name,
      size: file.size,
      type: file.type,
      fileObj: file
    }));

    setContextData(prev => ({
      ...prev,
      files: [...prev.files, ...newFiles]
    }));

    showMessage(`Added ${files.length} file(s) for staging`, 'success');
  };

  const filterData = () => {
    let filtered = [...refData];

    if (searchTerm) {
      const search = searchTerm.toLowerCase();
      filtered = filtered.filter(item => {
        const desc = typeof item.desc === 'string' ? JSON.parse(item.desc) : item.desc;
        return (
          item.pK?.toLowerCase().includes(search) ||
          item.sK?.toLowerCase().includes(search) ||
          item.primaryCat?.toLowerCase().includes(search) ||
          desc?.searchkey?.full?.toLowerCase().includes(search)
        );
      });
    }

    if (categoryFilter !== 'all') {
      filtered = filtered.filter(item => {
        const desc = typeof item.desc === 'string' ? JSON.parse(item.desc) : item.desc;
        return desc?.contentCategory === categoryFilter;
      });
    }

    setFilteredData(filtered);
  };

  const getCategories = () => {
    const categories = new Set();
    refData.forEach(item => {
      const desc = typeof item.desc === 'string' ? JSON.parse(item.desc) : item.desc;
      if (desc?.contentCategory) {
        categories.add(desc.contentCategory);
      }
    });
    return ['all', ...Array.from(categories)];
  };

  const handleEdit = (item) => {
    setSelectedItem(JSON.parse(JSON.stringify(item)));
    setEditMode(true);
    setIsAdding(false);
    setShowAdvanced(false);
  };

  const handleSave = () => {
    // Add validation
    if (!selectedItem.pK || !selectedItem.sK) {
      showMessage('PK and SK are required', 'error');
      return;
    }

    if (!selectedItem.desc?.countryCode) {
      showMessage('Country code is required', 'error');
      return;
    }

    if (!selectedItem.desc?.contentCategory) {
      showMessage('Content category is required', 'error');
      return;
    }

    // Ensure searchkey is properly formatted
    if (!selectedItem.desc?.searchkey?.full) {
      showMessage('Search key is required', 'error');
      return;
    }

    // If adding new item, check for duplicates
    if (isAdding) {
      const exists = refData.some(item =>
        item.pK === selectedItem.pK && item.sK === selectedItem.sK
      );
      if (exists) {
        showMessage('Item with this PK/SK already exists', 'error');
        return;
      }
    }

    // Update timestamps
    selectedItem.updatedAt = new Date().toISOString();
    if (isAdding) {
      selectedItem.createdAt = new Date().toISOString();
    }

    const updatedData = isAdding
      ? [...refData, selectedItem]
      : refData.map(item =>
        item.pK === selectedItem.pK && item.sK === selectedItem.sK
          ? selectedItem
          : item
      );

    const change = {
      type: isAdding ? 'add' : 'update',
      item: selectedItem,
      timestamp: new Date().toISOString(),
      user: 'current-user'
    };

    savePendingChanges([...pendingChanges, change]);
    saveRefData(updatedData);
    setEditMode(false);
    setIsAdding(false);
    setSelectedItem(null);
    showMessage(`Item ${isAdding ? 'added' : 'updated'} successfully!`, 'success');
  };

  const handleDelete = (item) => {
    if (confirm(`Delete ${item.sK}?`)) {
      const updatedData = refData.filter(i => !(i.pK === item.pK && i.sK === item.sK));

      const change = {
        type: 'delete',
        item: item,
        timestamp: new Date().toISOString(),
        user: 'current-user'
      };

      savePendingChanges([...pendingChanges, change]);
      saveRefData(updatedData);
      showMessage('Item deleted! Ready to create PR.', 'success');
    }
  };

  // Smart Input Component with Datalist
  const SmartInput = ({ label, value, onChange, options, placeholder, onSelect }) => {
    const listId = `list-${label.replace(/\s+/g, '-').toLowerCase()}`;

    return (
      <div>
        <label className="block text-sm font-medium mb-1">{label}</label>
        <input
          type="text"
          list={listId}
          value={value}
          onChange={(e) => {
            onChange(e.target.value);
            if (onSelect) onSelect(e.target.value);
          }}
          placeholder={placeholder}
          className="w-full px-3 py-2 border rounded"
        />
        <datalist id={listId}>
          {options.map((opt, idx) => (
            <option key={idx} value={opt} />
          ))}
        </datalist>
      </div>
    );
  };

  // Extract unique values for dropdowns
  const getUniqueValues = (field, subField = null) => {
    const values = new Set();
    refData.forEach(item => {
      if (subField && item.desc) {
        const desc = typeof item.desc === 'string' ? JSON.parse(item.desc) : item.desc;
        if (desc && desc[subField]) values.add(desc[subField]);
      } else if (item[field]) {
        values.add(item[field]);
      }
    });
    return Array.from(values).sort();
  };

  // Auto-fill logic based on PK
  const handlePKChange = (newPK) => {
    setSelectedItem(prev => ({ ...prev, pK: newPK }));

    // Find a matching record to copy attributes from
    const match = refData.find(item => item.pK === newPK);
    if (match) {
      const desc = typeof match.desc === 'string' ? JSON.parse(match.desc) : match.desc;
      setSelectedItem(prev => ({
        ...prev,
        primaryCat: match.primaryCat,
        desc: {
          ...prev.desc,
          countryCode: desc?.countryCode || prev.desc.countryCode,
          contentCategory: desc?.contentCategory || prev.desc.contentCategory,
          defaultLang: desc?.defaultLang || prev.desc.defaultLang
        }
      }));
    }
  };

  const handleAdd = () => {
    const newItem = {
      pK: '',
      sK: '',
      eventType: 'trivia',
      status: 'active',
      primaryCat: '',
      subCategory: '',
      path: '',
      desc: {
        searchkey: {
          primary: '',
          secondary: '',
          full: ''
        },
        countryCode: '',
        defaultLang: 'eng',
        otherLangs: [],
        contentCategory: 'trivia',
        userContext: ''
      },
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString()
    };

    setSelectedItem(newItem);
    setEditMode(true);
    setIsAdding(true);
    setShowAdvanced(false);
  };

  const handleGenerateWithAI = async () => {
    if (!prompt.trim() && wizardStep !== 3) {
      showMessage('Please enter items or a prompt', 'error');
      return;
    }

    setLoading(true);
    try {
      // Download the prompt for Python script
      const promptData = {
        mode: wizardStep === 3 ? 'wizard' : 'freeform',
        wizard: wizardStep === 3 ? wizardData : null,
        prompt: wizardStep === 3 ? wizardData.items : prompt,
        timestamp: new Date().toISOString(),
        app: selectedApp,
        env: selectedEnv
      };

      const dataStr = JSON.stringify(promptData, null, 2);
      const dataBlob = new Blob([dataStr], { type: 'application/json' });
      const url = URL.createObjectURL(dataBlob);
      const link = document.createElement('a');
      link.href = url;
      link.download = 'ai_generation_request.json';
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(url);

      showMessage(
        'Generation request saved. Run: python enhanced_prompt_multilang.py',
        'success'
      );

      // Show instructions
      alert(
        'To generate data:\n\n' +
        '1. Download completed: ai_generation_request.json\n' +
        '2. Open terminal in project directory\n' +
        '3. Run: python enhanced_prompt_multilang.py\n' +
        '4. Select AI Mode and paste your prompt\n' +
        '5. After generation, upload the ref_data_delta.json back here'
      );

    } catch (error) {
      showMessage('Generation failed: ' + error.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleCreatePR = () => {
    if (pendingChanges.length === 0) {
      showMessage('No pending changes to submit', 'error');
      return;
    }

    // In real implementation, this would call GitHub API
    const prSummary = {
      title: `RefData Update - ${pendingChanges.length} changes`,
      changes: pendingChanges,
      timestamp: new Date().toISOString()
    };

    showMessage('PR would be created with: ' + JSON.stringify(prSummary, null, 2), 'success');
  };

  const showMessage = (text, type) => {
    setMessage({ text, type });
    setTimeout(() => setMessage(null), 5000);
  };

  const renderInstructionsTab = () => (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-xl font-bold mb-4">🚀 Complete Workflow</h3>

        <div className="space-y-6">
          <div>
            <h4 className="font-semibold mb-2">1️⃣ Generate Metadata (Two Options)</h4>
            <div className="bg-blue-50 p-4 rounded-lg space-y-2">
              <p className="font-medium">Option A: Use Dashboard (Quick)</p>
              <ul className="text-sm space-y-1 ml-4">
                <li>• Go to "Wizard & AI" tab</li>
                <li>• Enter items using the wizard or freeform</li>
                <li>• Click Generate - creates entries locally</li>
              </ul>

              <p className="font-medium mt-3">Option B: Use Python Script (Advanced)</p>
              <ul className="text-sm space-y-1 ml-4">
                <li>• Run: <code className="bg-gray-200 px-1">python enhanced_prompt_multilang.py</code></li>
                <li>• Choose AI or Manual mode</li>
                <li>• Generates: output/ref_data_delta.json</li>
                <li>• Upload here via Browse tab</li>
              </ul>
            </div>
          </div>

          <div>
            <h4 className="font-semibold mb-2">2️⃣ Generate Questions</h4>
            <div className="bg-green-50 p-4 rounded-lg">
              <p className="text-sm mb-2">Once you have metadata:</p>
              <pre className="bg-gray-800 text-white p-3 rounded text-xs overflow-x-auto">
                export PERPLEXITY_API_KEY='your-key'
                python enhanced_trivia_generator.py amplify_outputs.dart
              </pre>
              <p className="text-sm mt-2">This generates 30 questions per item in specified languages</p>
            </div>
          </div>

          <div>
            <h4 className="font-semibold mb-2">3️⃣ Deploy to AWS</h4>
            <div className="bg-purple-50 p-4 rounded-lg">
              <p className="text-sm mb-2">The generator script automatically:</p>
              <ul className="text-sm space-y-1 ml-4">
                <li>✅ Merges delta into ref_data.json</li>
                <li>✅ Uploads questions to S3</li>
                <li>✅ Writes metadata to DynamoDB</li>
                <li>✅ Archives processed files</li>
              </ul>
            </div>
          </div>

          <div>
            <h4 className="font-semibold mb-2">🔄 Alternative: Orchestrator</h4>
            <div className="bg-yellow-50 p-4 rounded-lg">
              <p className="text-sm mb-2">Run complete pipeline in one command:</p>
              <pre className="bg-gray-800 text-white p-3 rounded text-xs overflow-x-auto">
                python pipeline_orchestrator_new.py amplify_outputs.dart --mode full
              </pre>
              <p className="text-sm mt-2">Handles metadata → questions → AWS deployment automatically</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );

  const renderBrowseTab = () => (
    <div className="space-y-4">
      <div className="flex gap-4 items-center bg-white p-4 rounded-lg shadow">
        <div className="flex-1 relative">
          <Search className="absolute left-3 top-3 w-5 h-5 text-gray-400" />
          <input
            type="text"
            placeholder="Search by PK, SK, category, or keywords..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-10 pr-4 py-2 border rounded-lg"
          />
        </div>
        <select
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          className="px-4 py-2 border rounded-lg"
        >
          {getCategories().map(cat => (
            <option key={cat} value={cat}>
              {cat === 'all' ? 'All Categories' : cat}
            </option>
          ))}
        </select>
        <input
          type="file"
          ref={fileInputRef}
          onChange={handleFileUpload}
          className="hidden"
          accept=".json"
        />
        <button
          onClick={() => fileInputRef.current.click()}
          className="flex items-center gap-2 px-4 py-2 border border-gray-300 rounded-lg hover:bg-gray-50"
        >
          <Upload className="w-4 h-4" /> Load Data
        </button>
        <button
          onClick={handleExportData}
          className="flex items-center gap-2 px-4 py-2 border border-gray-300 rounded-lg hover:bg-gray-50"
        >
          <FileText className="w-4 h-4" /> Export Data
        </button>
        <button
          onClick={handleAdd}
          className="flex items-center gap-2 px-4 py-2 bg-green-500 text-white rounded-lg hover:bg-green-600"
        >
          <Plus className="w-4 h-4" /> Add New
        </button>
      </div>

      {selectedItems.size > 0 && (
        <div className="flex items-center gap-2 p-2 bg-blue-50 border-b">
          <span className="text-sm font-medium">{selectedItems.size} selected</span>
          <button
            onClick={() => {
              const itemsToDelete = Array.from(selectedItems).map(idx => filteredData[idx]);
              if (confirm(`Delete ${itemsToDelete.length} items?`)) {
                const updatedData = refData.filter(item =>
                  !itemsToDelete.some(del => del.pK === item.pK && del.sK === item.sK)
                );
                saveRefData(updatedData);
                setSelectedItems(new Set());
                showMessage(`Deleted ${itemsToDelete.length} items`, 'success');
              }
            }}
            className="px-3 py-1 text-sm bg-red-500 text-white rounded hover:bg-red-600"
          >
            Delete Selected
          </button>
          <button
            onClick={() => setSelectedItems(new Set())}
            className="px-3 py-1 text-sm border rounded hover:bg-gray-50"
          >
            Clear Selection
          </button>
        </div>
      )}

      <div className="bg-white rounded-lg shadow overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-4 py-3 w-12">
                  <input
                    type="checkbox"
                    checked={selectedItems.size === filteredData.length && filteredData.length > 0}
                    onChange={(e) => {
                      if (e.target.checked) {
                        setSelectedItems(new Set(filteredData.map((_, idx) => idx)));
                      } else {
                        setSelectedItems(new Set());
                      }
                    }}
                    className="rounded border-gray-300"
                  />
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Category</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">PK</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">SK</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Primary Cat</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Country</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200">
              {filteredData.length === 0 ? (
                <tr>
                  <td colSpan="7" className="px-4 py-8 text-center text-gray-500">
                    No data found. Generate some data using AI or add manually.
                  </td>
                </tr>
              ) : (
                filteredData.map((item, idx) => {
                  const desc = typeof item.desc === 'string' ? JSON.parse(item.desc) : item.desc;
                  return (
                    <tr key={idx} className="hover:bg-gray-50">
                      <td className="px-4 py-3">
                        <input
                          type="checkbox"
                          checked={selectedItems.has(idx)}
                          onChange={(e) => {
                            const newSelected = new Set(selectedItems);
                            if (e.target.checked) {
                              newSelected.add(idx);
                            } else {
                              newSelected.delete(idx);
                            }
                            setSelectedItems(newSelected);
                          }}
                          className="rounded border-gray-300"
                        />
                      </td>
                      <td className="px-4 py-3">
                        <span className="px-2 py-1 text-xs rounded-full bg-blue-100 text-blue-800">
                          {desc?.contentCategory || 'unknown'}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-sm font-mono">{item.pK}</td>
                      <td className="px-4 py-3 text-sm font-mono">{item.sK}</td>
                      <td className="px-4 py-3 text-sm">{item.primaryCat}</td>
                      <td className="px-4 py-3 text-sm">
                        <span className="px-2 py-1 text-xs rounded bg-gray-100">
                          {desc?.countryCode || 'N/A'}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex gap-2">
                          <button
                            onClick={() => handleEdit(item)}
                            className="p-1 text-blue-600 hover:bg-blue-50 rounded"
                            title="Edit"
                          >
                            <Edit className="w-4 h-4" />
                          </button>
                          <button
                            onClick={() => handleDelete(item)}
                            className="p-1 text-red-600 hover:bg-red-50 rounded"
                            title="Delete"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
      {editMode && selectedItem && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-lg max-w-4xl w-full max-h-[90vh] overflow-y-auto p-6">
            <h3 className="text-xl font-bold mb-4">{isAdding ? 'Add New Item' : 'Edit Item'}</h3>

            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <SmartInput
                  label="PK (Partition Key)"
                  value={selectedItem.pK}
                  onChange={(val) => handlePKChange(val)}
                  options={getUniqueValues('pK')}
                  placeholder="e.g., questions#movies_IND"
                />
                <SmartInput
                  label="SK (Sort Key)"
                  value={selectedItem.sK}
                  onChange={(val) => setSelectedItem({ ...selectedItem, sK: val })}
                  options={getUniqueValues('sK')}
                  placeholder="e.g., actor=Name"
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <SmartInput
                  label="Primary Category"
                  value={selectedItem.primaryCat}
                  onChange={(val) => setSelectedItem({ ...selectedItem, primaryCat: val })}
                  options={getUniqueValues('primaryCat')}
                  placeholder="e.g., movies india"
                />
                <SmartInput
                  label="Content Category"
                  value={selectedItem.desc?.contentCategory || ''}
                  onChange={(val) => setSelectedItem({
                    ...selectedItem,
                    desc: { ...selectedItem.desc, contentCategory: val }
                  })}
                  options={getUniqueValues('desc', 'contentCategory')}
                  placeholder="e.g., trivia"
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <SmartInput
                  label="Country Code"
                  value={selectedItem.desc?.countryCode || ''}
                  onChange={(val) => setSelectedItem({
                    ...selectedItem,
                    desc: { ...selectedItem.desc, countryCode: val }
                  })}
                  options={getUniqueValues('desc', 'countryCode')}
                  placeholder="e.g., IND"
                />
                <SmartInput
                  label="User Context (Intent)"
                  value={selectedItem.desc?.userContext || ''}
                  onChange={(val) => setSelectedItem({
                    ...selectedItem,
                    desc: { ...selectedItem.desc, userContext: val }
                  })}
                  options={[]}
                  placeholder="e.g., Top 10 Villains"
                />
              </div>

              <div>
                <label className="block text-sm font-medium mb-1">Full Search Key</label>
                <input
                  type="text"
                  value={selectedItem.desc?.searchkey?.full || ''}
                  onChange={(e) => setSelectedItem({
                    ...selectedItem,
                    desc: {
                      ...selectedItem.desc,
                      searchkey: {
                        ...selectedItem.desc.searchkey,
                        full: e.target.value
                      }
                    }
                  })}
                  className="w-full px-3 py-2 border rounded"
                  placeholder="Search terms..."
                />
              </div>

              <div>
                <button
                  onClick={() => setShowAdvanced(!showAdvanced)}
                  className="text-sm text-blue-600 hover:text-blue-800 flex items-center gap-1 mb-2"
                >
                  {showAdvanced ? 'Hide' : 'Show'} Advanced JSON
                </button>

                {showAdvanced && (
                  <div>
                    <label className="block text-sm font-medium mb-1">Full JSON Object (Advanced)</label>
                    <textarea
                      value={JSON.stringify(selectedItem, null, 2)}
                      onChange={(e) => {
                        try {
                          setSelectedItem(JSON.parse(e.target.value));
                        } catch (err) { }
                      }}
                      rows={6}
                      className="w-full px-3 py-2 border rounded font-mono text-xs bg-gray-50"
                    />
                  </div>
                )}
              </div>

              <div className="flex gap-2 justify-end">
                <button
                  onClick={() => {
                    setEditMode(false);
                    setSelectedItem(null);
                    setIsAdding(false);
                  }}
                  className="px-4 py-2 border rounded hover:bg-gray-50"
                >
                  Cancel
                </button>
                <button
                  onClick={handleSave}
                  className="flex items-center gap-2 px-4 py-2 bg-blue-500 text-white rounded hover:bg-blue-600"
                >
                  <Save className="w-4 h-4" /> Save Changes
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

const root = ReactDOM.createRoot(document.getElementById('root'));
root.render(
  <ErrorBoundary>
    <RefDataAdminDashboard />
  </ErrorBoundary>
);
