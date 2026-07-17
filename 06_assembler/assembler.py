from enum import Enum, auto
import sys

class CommandType(Enum):
    A_Command = auto()
    C_Command = auto()
    L_Command = auto()

class Parser:
    def __init__(self, file):
        self.file = file
        self.curr_command = None

    # remove \n, white space, and commments 
    def _clean(self, line):
        return line.strip().replace(' ', '').split("//", 1)[0]
    
    def hasMoreCommands(self):
        pos = self.file.tell()
        line = self.file.readline()
        self.file.seek(pos)
        return line != ''   # line != EOF

    def advance(self):
        while True:
            line = self.file.readline()

            if not line:
                self.curr_command = None
                return
            
            command = self._clean(line)

            if command != '':
                self.curr_command = command
                return


    def command_type(self):
        c = self.curr_command
        
        if not c:
            return None
        elif c[0] == '@':
            return CommandType.A_Command
        elif c[0] == "(":
            return CommandType.L_Command
        else:
            return CommandType.C_Command
        
    def symbol(self):
        c = self.curr_command
        t = self.command_type()
        
        if t == CommandType.A_Command:
            return c[1:]
        elif t == CommandType.L_Command:
            return c.strip('()')
    
    def dest(self):
        c = self.curr_command

        if '=' in c:
            return c.split('=', 1)[0]
        else:
            return None

    def comp(self):
        c = self.curr_command
        return c.split(';', 1)[0].split('=', 1)[-1]
    
    def jump(self):
        c = self.curr_command
        if ';' in c:
            return c.split(';', 1)[1]
        else:
            return None
        
class Code:
    COMP_TABLE = {
        '0':    '0101010',
        '1':    '0111111',
        '-1':   '0111010',
        'D':    '0001100',
        'A':    '0110000',
        'M':    '1110000',
        '!D':   '0001101',
        '!A':   '0110001',
        '!M':   '1110001',
        '-D':   '0001111',
        '-A':   '0110011',
        '-M':   '1110011',
        'D+1':  '0011111',
        'A+1':  '0110111',
        'M+1':  '1110111',
        'D-1':  '0001110',
        'A-1':  '0110010',
        'M-1':  '1110010',
        'D+A':  '0000010',
        'D+M':  '1000010',
        'D-A':  '0010011',
        'D-M':  '1010011',
        'A-D':  '0000111',
        'M-D':  '1000111',
        'D&A':  '0000000',
        'D&M':  '1000000',
        'D|A':  '0010101',
        'D|M':  '1010101'
    }

    DEST_TABLE = {
        None:   '000',
        'M':    '001',
        'D':    '010',
        'MD':   '011',
        'A':    '100',
        'AM':   '101',
        'AD':   '110',
        'AMD':  '111'    
    }

    JUMP_TABLE = {
        None:   '000',
        'JGT':  '001',
        'JEQ':  '010',
        'JGE':  '011',
        'JLT':  '100',
        'JNE':  '101',
        'JLE':  '110',
        'JMP':  '111'
    }
    
    def __init__(self):
        self.SYMBOL_TABLE = {
            'R0':       0,
            'R1':       1,
            'R2':       2,
            'R3':       3,
            'R4':       4,
            'R5':       5,
            'R6':       6,
            'R7':       7,
            'R8':       8,
            'R9':       9,
            'R10':      10,
            'R11':      11,
            'R12':      12,
            'R13':      13,
            'R14':      14,
            'R15':      15,
            'SP':       0,
            'LCL':      1,
            'ARG':      2,
            'THIS':     3,
            'THAT':     4,
            'SCREEN':   16384,
            'KBD':      24576
        }

    def comp(self, mnemonic):
        return self.COMP_TABLE[mnemonic]
    
    def dest(self, mnemonic):
        return self.DEST_TABLE[mnemonic]
   
    def jump(self, mnemonic):
        return self.JUMP_TABLE[mnemonic]

def main():
    # input
    if len(sys.argv) != 2:
        print("Usage: python assembler.py <file.asm>")
        sys.exit(1)

    src_file = sys.argv[1]

    if not src_file.endswith(".asm"):
        print("Error: input file must end with .asm")
        sys.exit(1)

    dest_file = src_file.replace(".asm", ".hack")
    
    code = Code()
    
    # first pass to deal with labels
    rom_addr = 0
    with open(src_file, 'r') as src:
        parser = Parser(src) 
        while parser.hasMoreCommands():
            parser.advance()
            t = parser.command_type()
            if t == CommandType.A_Command or t == CommandType.C_Command:
                rom_addr += 1
            if t == CommandType.L_Command:
                symbol = parser.symbol()
                code.SYMBOL_TABLE[symbol] = rom_addr

    # second pass to translate to binary and write to hack file
    var_addr = 16
    rom_addr = 0
    
    with open(src_file, 'r') as src, open(dest_file, 'w') as dest:    
        parser = Parser(src) 
        while parser.hasMoreCommands():
            parser.advance()
            t = parser.command_type()
            
            if t == CommandType.A_Command:
                symbol = parser.symbol()
                if symbol.isdigit():
                    a = int(symbol)
                else:
                    if symbol in code.SYMBOL_TABLE:
                        a = int(code.SYMBOL_TABLE[symbol])
                    else:
                        code.SYMBOL_TABLE[symbol] = var_addr
                        a = var_addr
                        var_addr += 1
                        
                binary = f'{a:016b}'    # convert to 16 bit binary number
                dest.write(binary + '\n')
            
            elif t == CommandType.C_Command:
                c = parser.comp()
                d = parser.dest()
                j = parser.jump()

                cc = code.comp(c)
                dd = code.dest(d)
                jj = code.jump(j)
                
                binary = '111' + cc + dd + jj
                dest.write(binary + '\n')

            elif t == CommandType.L_Command:
                continue

if __name__ == "__main__":
    main()

