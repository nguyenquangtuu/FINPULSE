const formatTlv = (tag, value) => {
  const text = String(value);
  return `${tag}${String(text.length).padStart(2, '0')}${text}`;
};

const calculateCrc16 = (value) => {
  let crc = 0xffff;

  for (let index = 0; index < value.length; index += 1) {
    crc ^= value.charCodeAt(index) << 8;
    for (let bit = 0; bit < 8; bit += 1) {
      crc = crc & 0x8000 ? ((crc << 1) ^ 0x1021) & 0xffff : (crc << 1) & 0xffff;
    }
  }

  return crc.toString(16).toUpperCase().padStart(4, '0');
};

export const buildVietQrPayload = (bankBin, accountNumber) => {
  const bin = String(bankBin || '');
  const account = String(accountNumber || '');

  if (!/^\d{6}$/.test(bin)) {
    throw new Error('Mã BIN ngân hàng phải gồm 6 chữ số');
  }
  if (!/^\d{4,25}$/.test(account)) {
    throw new Error('Số tài khoản phải gồm 4 đến 25 chữ số');
  }

  const transferAccount = [
    formatTlv('00', bin),
    formatTlv('01', account),
  ].join('');
  const merchantAccount = [
    formatTlv('00', 'A000000727'),
    formatTlv('01', transferAccount),
    formatTlv('02', 'QRIBFTTA'),
  ].join('');
  const data = [
    formatTlv('00', '01'),
    formatTlv('01', '11'),
    formatTlv('38', merchantAccount),
    formatTlv('52', '0000'),
    formatTlv('53', '704'),
    formatTlv('58', 'VN'),
  ].join('');
  const payloadWithCrcTag = `${data}6304`;

  return `${payloadWithCrcTag}${calculateCrc16(payloadWithCrcTag)}`;
};
