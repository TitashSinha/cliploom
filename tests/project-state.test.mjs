import test from 'node:test';
import assert from 'node:assert/strict';
import { acceptProject } from '../src/project-state.ts';

test('late responses cannot replace a different open project',()=>{
  const current={id:'new',revision:3};
  assert.equal(acceptProject(current,{id:'old',revision:50},'studio/new'),current);
});
test('older snapshots cannot stop polling a newer queued job',()=>{
  const queued={id:'same',revision:5,status:'queued'};
  assert.equal(acceptProject(queued,{id:'same',revision:4,status:'ready'},'studio/same'),queued);
});
test('the current route accepts newer state only',()=>{
  const current={id:'same',revision:4};
  const fresh={id:'same',revision:6};
  assert.equal(acceptProject(current,fresh,'studio/same'),fresh);
  assert.equal(acceptProject(current,fresh,'library'),current);
});
