% ISO core. Both inputs are ground data; no user-supplied term is called.


derive([intro,P], H, [pi,Domain,Body]) :-
    length(H,N), open_body(Body,0,[rigid,N],Opened),
    derive(P,[Domain|H],Opened).
derive([use,I], H, G) :- lookup(I,H,T), T == G.
derive([mp,F,A], H, G) :-
    infer(F,H,[pi,Domain,Body]), derive(A,H,Domain),
    witness(A,H,V), open_body(Body,0,V,Result), Result == G.
derive([unit], _, ['One']).
derive([first,I], H, G) :- lookup(I,H,[sig,T,_]), T == G.
derive([pair,A,B], H, [sig,D,Body]) :-
    derive(A,H,D), witness(A,H,V), open_body(Body,0,V,T), derive(B,H,T).
derive([project,I], H, G) :-
    lookup(I,H,[sig,_,Body]), witness([use,I],H,V),
    open_body(Body,0,[fst,V],T), T == G.
derive([refl], _, [id,_,A,B]) :- A == B.
derive([ordered_field], _, [field,Names,Relations]) :-
    coordinates(Names,Env), relations(Relations,Env).
infer([use,I],H,T) :- lookup(I,H,T).
infer([mp,F,A],H,T) :-
    infer(F,H,[pi,D,B]), derive(A,H,D), witness(A,H,V), open_body(B,0,V,T).
witness([use,I],H,[rigid,N]) :- length(H,L), N is L-I-1.
witness([mp,F,A],H,[app,X,Y]) :- witness(F,H,X), witness(A,H,Y).
witness([first,I],H,[fst,V]) :- witness([use,I],H,V).
witness([project,I],H,[snd,V]) :- witness([use,I],H,V).
witness([pair,A,B],H,[pair,X,Y]) :- witness(A,H,X), witness(B,H,Y).
witness([unit],_,['UnitVal']).

lookup(I,_,_) :- integer(I), I < 0, !, fail.
lookup(0,[T|_],T).
lookup(I,[_|Hs],T) :- integer(I), I > 0, J is I-1, lookup(J,Hs,T).
open_body([bound,I],D,V,R) :- !,
    (I =:= D -> R=V ; I>D -> J is I-1, R=[bound,J] ; R=[bound,I]).
open_body([K,A,B],D,V,[K,X,Y]) :- (K==pi ; K==sig), !,
    open_body(A,D,V,X), E is D+1, open_body(B,E,V,Y).
open_body([app,A,B],D,V,[app,X,Y]) :- !, open_body(A,D,V,X), open_body(B,D,V,Y).
open_body([id,A,B,C],D,V,[id,X,Y,Z]) :- !,
    open_body(A,D,V,X), open_body(B,D,V,Y), open_body(C,D,V,Z).
open_body([K,A],D,V,[K,X]) :- (K==fst ; K==snd), !, open_body(A,D,V,X).
open_body(X,_,_,X).

% An ordered tuple is parameterized by an unrestricted origin and arbitrary
% strictly positive gaps. Polynomial coefficient tests are sufficient, not complete.
coordinates([],[]).
coordinates([X|Xs],[X-[m([0],1)]|Env]) :- coords(Xs,1,[m([0],1)],Env).
coords([],_,_,[]).
coords([X|Xs],N,A,[X-B|Rest]) :-
    plus(A,[m([N],1)],B), M is N+1, coords(Xs,M,B,Rest).
variable(X,[K-V|_],V) :- X == K, !.
variable(X,[_|Rest],V) :- variable(X,Rest,V).

% Canonical sparse polynomials; a sorted multiset of indices names a monomial.
plus([],B,B).
plus([m(K,C)|A],B,R) :- insert(K,C,B,B1), plus(A,B1,R).
insert(_,0,B,B) :- !.
insert(K,C,[],[m(K,C)]).
insert(K,C,[m(J,D)|B],R) :-
    compare(O,K,J),
    (O = (=) -> E is C+D, (E =:= 0 -> R=B ; R=[m(K,E)|B])
    ; O = (<) -> R=[m(K,C),m(J,D)|B]
    ; R=[m(J,D)|Tail], insert(K,C,B,Tail)).
merge([],B,B).
merge([X|Xs],[],[X|Xs]).
merge([X|Xs],[Y|Ys],R) :-
    (X=<Y -> R=[X|T], merge(Xs,[Y|Ys],T)
    ; R=[Y|T], merge([X|Xs],Ys,T)).
scale(_,_,[],[]).
scale(K,C,[m(J,D)|B],[m(L,E)|T]) :-
    merge(K,J,L), E is C*D, scale(K,C,B,T).
times([],_,[]).
times([m(K,C)|A],B,R) :- scale(K,C,B,S), times(A,B,T), plus(S,T,R).
positive([M|Ms]) :- nonnegative_terms([M|Ms]), strict_term([M|Ms]).
nonnegative_terms([]).
nonnegative_terms([m(K,C)|Ms]) :- C>0, even_origin(K), nonnegative_terms(Ms).
even_origin([0,0|Ks]) :- !, even_origin(Ks).
even_origin([]).
even_origin([K|_]) :- K>0.
strict_term([m([],_)|_]) :- !.
strict_term([m([K|_],_)|_]) :- K>0, !.
strict_term([_|Ms]) :- strict_term(Ms).

% Every fraction returned here has a provably positive denominator.
expr([rat,N,D],_,A,[m([],D)]) :- integer(N), integer(D), D>0, insert([],N,[],A).
expr([var,X],E,A,[m([],1)]) :- variable(X,E,A).
expr([Op,X,Y],E,R,S) :-
    expr(X,E,A,B), expr(Y,E,C,D), operation(Op,A,B,C,D,R,S).
operation(add,A,B,C,D,R,S) :-
    times(A,D,U), times(B,C,V), plus(U,V,R), times(B,D,S).
operation(sub,A,B,C,D,R,S) :-
    scale([],-1,C,Neg), operation(add,A,B,Neg,D,R,S).
operation(mul,A,B,C,D,R,S) :- times(A,C,R), times(B,D,S).
operation(div,A,B,C,D,R,S) :- positive(C), times(A,D,R), times(B,C,S).
relations([], _).
relations([[Op,A,B]|Rs],E) :-
    expr([sub,B,A],E,Diff,_), sign_check(Op,Diff), relations(Rs,E).
sign_check(eq,[]).
sign_check(lt,D) :- positive(D).
sign_check(le,D) :- nonnegative_terms(D).
