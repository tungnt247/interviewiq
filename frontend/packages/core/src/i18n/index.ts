// UI strings (the interview itself runs in the interview language chosen per session;
// this is only the app chrome). Add a locale = add one object with the same keys.
import { createI18n } from 'vue-i18n'
import { aiEn, aiVi } from './features'

const vi = {
  app: { name: 'InterviewIQ', tagline: 'Luyện phỏng vấn với AI — sát JD, đa ngôn ngữ, có lộ trình ôn tập' },
  nav: { dashboard: 'Tổng quan', practice: 'Luyện tập', plan: 'Lộ trình', appearance: 'Ngoại hình', settings: 'Cài đặt', logout: 'Đăng xuất', home: 'Trang chủ', profile: 'Tài khoản' },
  common: { back: 'Quay lại', next: 'Tiếp tục', cancel: 'Huỷ', save: 'Lưu', delete: 'Xoá', retry: 'Thử lại', loading: 'Đang tải…', minutes: '{n} phút', questions: '{n} câu hỏi', hours: '{n} giờ', error: 'Có lỗi xảy ra', optional: 'Không bắt buộc', recommended: 'Đề xuất', auto: 'Tự động', language: 'Ngôn ngữ giao diện', confirmDelete: 'Xoá buổi phỏng vấn này?' },
  login: { usp: ['CV + JD → bộ câu hỏi sát yêu cầu', 'Video call với chuyên gia AI · 🇻🇳 🇬🇧 🇯🇵 🇨🇳 🇰🇷', 'Feedback chi tiết + lộ trình theo roadmap.sh'], title: 'Đăng nhập', userId: 'Mã người dùng', userIdHint: 'Môi trường dev: nhập bất kỳ (vd. email)', submit: 'Vào ứng dụng', devNote: 'Bản dev dùng token thử nghiệm. Bản production sẽ đăng nhập qua SSO / Google.' },
  dashboard: {
    hello: 'Xin chào, {name}', subtitle: 'Sẵn sàng cho buổi luyện tập tiếp theo?',
    newPractice: 'Luyện tập mới', sessions: 'Buổi đã luyện', avgScore: 'Điểm trung bình', lastScore: 'Điểm gần nhất', progress: 'Tiến bộ',
    recent: 'Buổi gần đây', empty: 'Chưa có buổi phỏng vấn nào', emptyHint: 'Tải CV và JD lên để tạo bộ câu hỏi đầu tiên.',
    viewResults: 'Xem kết quả', continue: 'Tiếp tục', loadMore: 'Xem thêm',
  },
  status: { created: 'Chưa bắt đầu', live: 'Đang diễn ra', completed: 'Đang chấm', evaluating: 'Đang chấm', evaluated: 'Đã chấm', failed: 'Lỗi', abandoned: 'Đã huỷ' },
  mode: { video: 'Video call', voice: 'Gọi thoại', text: 'Nhắn tin' },
  domain: { it: 'Công nghệ thông tin', comtor: 'Comtor / Phiên dịch IT' },
  prep: {
    title: 'Tạo buổi luyện tập',
    steps: { docs: 'Tài liệu', setup: 'Thiết lập', expert: 'Chuyên gia', style: 'Style', review: 'Bộ câu hỏi' },
    cv: 'CV của bạn', jd: 'Mô tả công việc (JD)', drop: 'Kéo thả hoặc bấm để chọn file', formats: 'PDF, DOCX, TXT · tối đa 10 MB',
    parsing: 'Đang phân tích…', parsed: 'Đã phân tích', needOne: 'Cần ít nhất CV hoặc JD',
    domain: 'Ngành', language: 'Ngôn ngữ phỏng vấn', secondary: 'Ngôn ngữ dịch sang (Comtor)', level: 'Cấp độ', levelAuto: 'Tự nhận diện từ JD/CV', count: 'Số câu hỏi',
    expertAuto: 'Để hệ thống chọn theo JD', expertAutoHint: 'Chọn chuyên gia phù hợp nhất với vị trí',
    styleDefault: 'Mặc định của chuyên gia', followUps: 'Hỏi thêm {min}–{max}', hints: 'Có gợi ý', countMul: '×{n} số câu',
    mode: 'Hình thức', generate: 'Tạo bộ câu hỏi', generating: 'Đang tạo bộ câu hỏi phù hợp với bạn…',
    fit: 'Mức độ phù hợp với JD', matched: 'Kỹ năng đã có', missing: 'Kỹ năng còn thiếu', start: 'Bắt đầu phỏng vấn',
    difficulty: 'Độ khó', appearance: 'Tuỳ chỉnh ngoại hình',
  },
  interview: {
    question: 'Câu {n}/{total}', followUp: 'Hỏi thêm', you: 'Bạn', placeholder: 'Nhập câu trả lời…', send: 'Gửi',
    end: 'Kết thúc', endConfirm: 'Kết thúc buổi phỏng vấn? Các câu đã trả lời vẫn được chấm.', connecting: 'Đang kết nối…',
    joinTitle: 'Sẵn sàng vào phòng', join: 'Vào phòng phỏng vấn', mic: 'Mic', camera: 'Camera', look: 'Ngoại hình',
    done: 'Buổi phỏng vấn đã kết thúc', seeResults: 'Xem kết quả', elapsed: 'Thời gian', listening: 'Đang nghe…', speaking: 'Đang nói…',
    permission: 'Cần quyền camera và micro để phỏng vấn video.',
  },
  results: {
    title: 'Kết quả phỏng vấn', waiting: 'AI đang chấm bài của bạn…', overall: 'Điểm tổng', competencies: 'Năng lực',
    target: 'Mục tiêu', notAssessed: 'Chưa đánh giá', strengths: 'Điểm mạnh', improvements: 'Cần cải thiện', nextSteps: 'Bước tiếp theo',
    communication: 'Giao tiếp', pace: 'Tốc độ nói', fillers: 'Từ đệm', avgLength: 'Độ dài TB', talkRatio: 'Tỉ lệ nói',
    perMin: '{unit}/phút', unitWord: 'từ', unitChar: 'ký tự', paceFlag: { slow: 'Hơi chậm', ok: 'Vừa phải', fast: 'Hơi nhanh' },
    perQuestion: 'Chi tiết từng câu', evidence: 'Dẫn chứng', betterAnswer: 'Gợi ý trả lời tốt hơn', languageNotes: 'Góp ý ngôn ngữ',
    transcript: 'Bản ghi', practiceAgain: 'Luyện lại', signal: { strong_no: 'Chưa đạt', no: 'Chưa đạt', lean_no: 'Gần đạt', lean_yes: 'Khá', yes: 'Đạt', strong_yes: 'Rất tốt' },
    failed: 'Chấm điểm thất bại',
  },
  plan: {
    title: 'Lộ trình ôn tập', waiting: 'Đang lập lộ trình…', gaps: 'Khoảng trống cần lấp', week: 'Tuần {n}', totalHours: 'Tổng {n} giờ',
    priority: { high: 'Ưu tiên cao', medium: 'Trung bình', low: 'Thấp' }, current: 'Hiện tại', roadmaps: 'Học & theo dõi trên roadmap.sh',
    projects: 'Dự án thực hành', questions: 'Câu hỏi phỏng vấn', stage: { beginner: 'Cơ bản', intermediate: 'Trung cấp', advanced: 'Nâng cao' },
    practice: 'Thực hành', milestone: 'Kiểm tra mốc', none: 'Chưa có lộ trình — hoàn thành một buổi phỏng vấn để nhận lộ trình.',
    fromInterview: 'Từ buổi phỏng vấn {date}', done: 'đã xong',
  },
  appearance: { title: 'Ngoại hình', subtitle: 'Tuỳ chỉnh người phỏng vấn AI và hình ảnh của bạn khi gọi video' },
}

type Messages = typeof vi

const en: Messages = {
  app: { name: 'InterviewIQ', tagline: 'Practise interviews with AI — tailored to the JD, multilingual, with a study roadmap' },
  nav: { dashboard: 'Dashboard', practice: 'Practice', plan: 'Roadmap', appearance: 'Appearance', settings: 'Settings', logout: 'Log out', home: 'Home', profile: 'Account' },
  common: { back: 'Back', next: 'Continue', cancel: 'Cancel', save: 'Save', delete: 'Delete', retry: 'Retry', loading: 'Loading…', minutes: '{n} min', questions: '{n} questions', hours: '{n} h', error: 'Something went wrong', optional: 'Optional', recommended: 'Recommended', auto: 'Auto', language: 'App language', confirmDelete: 'Delete this interview?' },
  login: { usp: ['CV + JD → a question set tailored to the role', 'Video calls with AI experts · 🇻🇳 🇬🇧 🇯🇵 🇨🇳 🇰🇷', 'Detailed feedback + a roadmap.sh study plan'], title: 'Sign in', userId: 'User ID', userIdHint: 'Dev environment: enter anything (e.g. email)', submit: 'Continue', devNote: 'Dev build uses a test token. Production signs in with SSO / Google.' },
  dashboard: {
    hello: 'Hi, {name}', subtitle: 'Ready for your next practice session?',
    newPractice: 'New practice', sessions: 'Sessions', avgScore: 'Average score', lastScore: 'Latest score', progress: 'Progress',
    recent: 'Recent sessions', empty: 'No interviews yet', emptyHint: 'Upload your CV and a JD to create your first question set.',
    viewResults: 'View results', continue: 'Continue', loadMore: 'Load more',
  },
  status: { created: 'Not started', live: 'In progress', completed: 'Scoring', evaluating: 'Scoring', evaluated: 'Scored', failed: 'Failed', abandoned: 'Abandoned' },
  mode: { video: 'Video call', voice: 'Voice call', text: 'Chat' },
  domain: { it: 'Information Technology', comtor: 'Comtor / IT interpreter' },
  prep: {
    title: 'New practice session',
    steps: { docs: 'Documents', setup: 'Setup', expert: 'Interviewer', style: 'Style', review: 'Questions' },
    cv: 'Your CV', jd: 'Job description (JD)', drop: 'Drop a file or click to browse', formats: 'PDF, DOCX, TXT · up to 10 MB',
    parsing: 'Analysing…', parsed: 'Analysed', needOne: 'Add at least a CV or a JD',
    domain: 'Field', language: 'Interview language', secondary: 'Interpret into (Comtor)', level: 'Level', levelAuto: 'Detect from JD/CV', count: 'Questions',
    expertAuto: 'Let us pick from the JD', expertAutoHint: 'The best-matching expert for the role',
    styleDefault: "Expert's default", followUps: '{min}–{max} follow-ups', hints: 'Hints', countMul: '×{n} questions',
    mode: 'Format', generate: 'Generate questions', generating: 'Generating your tailored question set…',
    fit: 'Fit with the JD', matched: 'Skills you have', missing: 'Missing skills', start: 'Start interview',
    difficulty: 'Difficulty', appearance: 'Customise appearance',
  },
  interview: {
    question: 'Question {n}/{total}', followUp: 'Follow-up', you: 'You', placeholder: 'Type your answer…', send: 'Send',
    end: 'End', endConfirm: 'End the interview? Answered questions will still be scored.', connecting: 'Connecting…',
    joinTitle: 'Ready to join', join: 'Join interview', mic: 'Mic', camera: 'Camera', look: 'Appearance',
    done: 'The interview has ended', seeResults: 'See results', elapsed: 'Elapsed', listening: 'Listening…', speaking: 'Speaking…',
    permission: 'Camera and microphone access is needed for video interviews.',
  },
  results: {
    title: 'Interview results', waiting: 'AI is scoring your interview…', overall: 'Overall', competencies: 'Competencies',
    target: 'Target', notAssessed: 'Not assessed', strengths: 'Strengths', improvements: 'To improve', nextSteps: 'Next steps',
    communication: 'Communication', pace: 'Pace', fillers: 'Filler words', avgLength: 'Avg length', talkRatio: 'Talk ratio',
    perMin: '{unit}/min', unitWord: 'words', unitChar: 'chars', paceFlag: { slow: 'A bit slow', ok: 'Good', fast: 'A bit fast' },
    perQuestion: 'Question by question', evidence: 'Evidence', betterAnswer: 'A stronger answer', languageNotes: 'Language notes',
    transcript: 'Transcript', practiceAgain: 'Practise again', signal: { strong_no: 'Not yet', no: 'Not yet', lean_no: 'Almost', lean_yes: 'Fair', yes: 'Pass', strong_yes: 'Excellent' },
    failed: 'Scoring failed',
  },
  plan: {
    title: 'Study roadmap', waiting: 'Building your roadmap…', gaps: 'Gaps to close', week: 'Week {n}', totalHours: '{n} h total',
    priority: { high: 'High priority', medium: 'Medium', low: 'Low' }, current: 'Current', roadmaps: 'Study & track on roadmap.sh',
    projects: 'Projects', questions: 'Interview questions', stage: { beginner: 'Beginner', intermediate: 'Intermediate', advanced: 'Advanced' },
    practice: 'Practice', milestone: 'Milestone check', none: 'No roadmap yet — finish an interview to get one.',
    fromInterview: 'From the interview on {date}', done: 'done',
  },
  appearance: { title: 'Appearance', subtitle: 'Customise the AI interviewer and how you appear on video' },
}

export type UiLocale = 'vi' | 'en'
export const messages = { vi: { ...vi, ai: aiVi }, en: { ...en, ai: aiEn } }

export function createIqI18n(locale: UiLocale = 'vi') {
  return createI18n({ legacy: false, locale, fallbackLocale: 'en', messages })
}
