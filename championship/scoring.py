"""Proposed scoring policy v1; independent of UI and client-supplied scores."""
import unicodedata

LEADS = tuple('ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ')
VOWELS = tuple('ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ')
TAILS = ('', *tuple('ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ'))
COMPOUND = dict(zip('ㅘㅙㅚㅝㅞㅟㅢㄳㄵㄶㄺㄻㄼㄽㄾㄿㅀㅄ', ('ㅗㅏ','ㅗㅐ','ㅗㅣ','ㅜㅓ','ㅜㅔ','ㅜㅣ','ㅡㅣ','ㄱㅅ','ㄴㅈ','ㄴㅎ','ㄹㄱ','ㄹㅁ','ㄹㅂ','ㄹㅅ','ㄹㅌ','ㄹㅍ','ㄹㅎ','ㅂㅅ')))

def units(text):
    out=[]
    for c in unicodedata.normalize('NFC', text):
        n=ord(c)-0xAC00
        if 0 <= n < 11172:
            parts=LEADS[n//588]+VOWELS[n//28%21]+TAILS[n%28]
            out.extend(''.join(COMPOUND.get(x,x) for x in parts))
        else:
            out.extend(COMPOUND.get(c,c))
    return ''.join(out)

def compare(target, submitted):
    """Exact Levenshtein distance and matched units in a minimum-edit alignment.
    Ties prefer the alignment with more exact matches. O(n*m), bounded by input caps.
    """
    a,b=units(target),units(submitted)
    if a==b:
        return len(a),0,len(a)
    # Trim shared prefix/suffix so common typing errors are inexpensive.
    p=0
    while p<min(len(a),len(b)) and a[p]==b[p]: p+=1
    x,y=a[p:],b[p:]; s=0
    while s<min(len(x),len(y)) and x[-1-s]==y[-1-s]: s+=1
    if s: x,y=x[:-s],y[:-s]
    if len(x)<len(y): x,y=y,x
    prev=[(j,0) for j in range(len(y)+1)]
    for i,c in enumerate(x,1):
        row=[(i,0)]
        for j,d in enumerate(y,1):
            cost,neg=prev[j-1]
            row.append(min((cost+(c!=d),neg-(c==d)),(prev[j][0]+1,prev[j][1]),(row[-1][0]+1,row[-1][1])))
        prev=row
    dist,neg=prev[-1]
    return p+s-neg,dist,max(len(a),len(b))

def aggregate(rows,elapsed_seconds):
    if elapsed_seconds<=0: raise ValueError('elapsed time must be positive')
    correct,errors,denominator=(sum(row[i] for row in rows) for i in range(3))
    return {'correct_units':correct,'edit_distance':errors,'denominator':denominator,'cpm':correct*60/elapsed_seconds,'accuracy':100*(1-errors/denominator) if denominator else 0.0}
