import React, { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../contexts/AuthContext';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { ArrowRight } from 'lucide-react';
import { getDocumentTitle } from '../../components/layout/navConfig';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';

export const Login = () => {
  const navigate = useNavigate();
  const { requestLogin, requestRegister, verifyOtp, isAuthenticated, user } = useAuth();
  useDocumentTitle(getDocumentTitle('/login'));

  const [mode, setMode] = useState('login'); // 'login' | 'register'
  const [step, setStep] = useState(1); // 1: Email, 2: OTP
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [otp, setOtp] = useState(['', '', '', '', '', '']);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [countdown, setCountdown] = useState(300); // 5 mins

  const otpRefs = useRef([]);

  useEffect(() => {
    if (isAuthenticated) {
      navigate(user?.role === 'ADMIN' ? '/admin' : '/');
    }
  }, [isAuthenticated, user, navigate]);

  useEffect(() => {
    let timer;
    if (step === 2 && countdown > 0) {
      timer = setInterval(() => setCountdown((c) => c - 1), 1000);
    }
    return () => clearInterval(timer);
  }, [step, countdown]);

  const handleSendOtp = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);

    try {
      if (mode === 'login') {
        await requestLogin(email);
      } else {
        if (!fullName.trim()) {
          throw new Error('Vui lòng nhập họ và tên');
        }
        await requestRegister(email, fullName);
      }
      setStep(2);
      setCountdown(300);
    } catch (err) {
      setError(err.message || 'Không thể gửi mã OTP. Vui lòng thử lại.');
    } finally {
      setLoading(false);
    }
  };

  const handleOtpChange = (index, value) => {
    const digits = String(value || '').replace(/\D/g, '');
    if (value && !digits) return;

    // Handle multi-digit mobile OS OTP autofill (e.g. iOS/Android one-time-code banner)
    if (digits.length > 1) {
      const nextOtp = [...otp];
      digits
        .slice(0, 6 - index)
        .split('')
        .forEach((char, offset) => {
          nextOtp[index + offset] = char;
        });
      setOtp(nextOtp);
      const focusIdx = Math.min(5, index + digits.length - 1);
      otpRefs.current[focusIdx]?.focus();
      return;
    }

    const newOtp = [...otp];
    newOtp[index] = digits.slice(-1);
    setOtp(newOtp);

    // Auto-focus next input
    if (digits && index < 5) {
      otpRefs.current[index + 1]?.focus();
    }
  };

  const handleOtpPaste = (index, e) => {
    const pasted = (e.clipboardData?.getData('text') || '').replace(/\D/g, '');
    if (!pasted) return;
    e.preventDefault();
    const nextOtp = [...otp];
    const startIdx = pasted.length >= 6 ? 0 : index;
    pasted
      .slice(0, 6 - startIdx)
      .split('')
      .forEach((char, offset) => {
        nextOtp[startIdx + offset] = char;
      });
    setOtp(nextOtp);
    const focusIdx = Math.min(5, startIdx + pasted.length - 1);
    otpRefs.current[focusIdx]?.focus();
  };

  const handleOtpKeyDown = (index, e) => {
    if (e.key === 'Backspace' && !otp[index] && index > 0) {
      otpRefs.current[index - 1]?.focus();
    }
  };

  const handleVerifyOtp = async (e) => {
    e.preventDefault();
    const otpCode = otp.join('');
    if (otpCode.length !== 6) {
      setError('Vui lòng nhập đủ 6 chữ số mã OTP');
      return;
    }

    setError('');
    setLoading(true);

    try {
      const loggedInUser = await verifyOtp(email, otpCode);
      navigate(loggedInUser?.role === 'ADMIN' ? '/admin' : '/');
    } catch (err) {
      setError(err.message || 'Mã OTP không chính xác hoặc đã hết hạn.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen supports-[height:100dvh]:min-h-dvh w-full flex items-center justify-center p-3.5 sm:p-4 bg-bg-main text-text-primary">
      <div className="w-full max-w-md bg-bg-surface border border-border-subtle rounded-lg shadow-xl p-5 sm:p-8">
        {/* Brand */}
        <div className="flex flex-col items-center gap-2 mb-6 text-center">
          <div className="w-10 h-10 rounded-lg bg-accent-primary text-white flex items-center justify-center font-bold text-base shadow-xs">
            FP
          </div>
          <h1 className="text-lg font-bold tracking-tight text-text-primary">
            FINPULSE
          </h1>
        </div>

        {/* Mode Switcher */}
        {step === 1 && (
          <div className="flex border-b border-border-subtle mb-6 text-xs">
            <button
              onClick={() => {
                setMode('login');
                setError('');
              }}
              className={`pb-2.5 font-medium flex-1 text-center transition-colors border-b-2 cursor-pointer ${
                mode === 'login'
                  ? 'border-accent-primary text-accent-primary font-semibold'
                  : 'border-transparent text-text-secondary hover:text-text-primary'
              }`}
            >
              Đăng nhập
            </button>
            <button
              onClick={() => {
                setMode('register');
                setError('');
              }}
              className={`pb-2.5 font-medium flex-1 text-center transition-colors border-b-2 cursor-pointer ${
                mode === 'register'
                  ? 'border-accent-primary text-accent-primary font-semibold'
                  : 'border-transparent text-text-secondary hover:text-text-primary'
              }`}
            >
              Đăng ký
            </button>
          </div>
        )}

        {error && (
          <div className="mb-4 p-3 rounded bg-status-negative/10 border border-status-negative/30 text-xs text-status-negative">
            {error}
          </div>
        )}

        {/* Step 1: Input Email Form */}
        {step === 1 ? (
          <form onSubmit={handleSendOtp} className="space-y-4">
            {mode === 'register' && (
              <Input
                label="Họ và tên"
                placeholder="Nguyễn Văn An"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                required
              />
            )}

            <Input
              label="Email"
              type="email"
              placeholder="tenban@email.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />

            <Button
              type="submit"
              className="w-full mt-2"
              loading={loading}
            >
              {mode === 'login' ? 'Đăng nhập' : 'Đăng ký'}
            </Button>
          </form>
        ) : (
          /* Step 2: Input 6-Digit OTP Form */
          <form onSubmit={handleVerifyOtp} className="space-y-5">
            <div className="text-center">
              <h2 className="text-sm font-semibold text-text-primary">
                Nhập mã OTP
              </h2>
              <p className="text-xs text-text-secondary mt-1 break-all">
                Mã xác thực đã gửi tới{' '}
                <span className="font-semibold text-text-primary">{email}</span>
              </p>
            </div>

            {/* 6 Digit Input Boxes */}
            <div className="flex justify-center gap-1.5 xs:gap-2">
              {otp.map((digit, idx) => (
                <input
                  key={idx}
                  ref={(el) => (otpRefs.current[idx] = el)}
                  type="text"
                  inputMode="numeric"
                  pattern="[0-9]*"
                  autoComplete={idx === 0 ? 'one-time-code' : 'off'}
                  maxLength={6}
                  aria-label={`Chữ số OTP thứ ${idx + 1}`}
                  value={digit}
                  onChange={(e) => handleOtpChange(idx, e.target.value)}
                  onPaste={(e) => handleOtpPaste(idx, e)}
                  onKeyDown={(e) => handleOtpKeyDown(idx, e)}
                  className="w-10 xs:w-11 sm:w-12 h-12 text-center text-base sm:text-lg font-bold bg-bg-main border border-border-subtle rounded focus:outline-none focus:border-accent-primary focus:ring-2 focus:ring-accent-primary/20 tabular-nums"
                  autoFocus={idx === 0}
                />
              ))}
            </div>

            <div className="flex items-center justify-between text-xs text-text-secondary">
              <span>
                Hiệu lực:{' '}
                <span className="font-semibold text-text-primary tabular-nums">
                  {Math.floor(countdown / 60)}:
                  {String(countdown % 60).padStart(2, '0')}
                </span>
              </span>
              <button
                type="button"
                disabled={countdown > 240}
                onClick={handleSendOtp}
                className="py-1.5 px-1 text-accent-primary hover:underline disabled:opacity-50 disabled:no-underline cursor-pointer"
              >
                Gửi lại mã
              </button>
            </div>

            <Button type="submit" className="w-full" loading={loading}>
              Xác nhận
            </Button>

            <button
              type="button"
              onClick={() => {
                setStep(1);
                setOtp(['', '', '', '', '', '']);
                setError('');
              }}
              className="w-full py-1.5 text-center text-xs text-text-secondary hover:text-text-primary cursor-pointer"
            >
              &larr; Đổi email khác
            </button>
          </form>
        )}
      </div>
    </div>
  );
};
